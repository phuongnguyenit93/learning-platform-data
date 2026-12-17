# Sentence embedding và truy hồi theo ngữ nghĩa

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Biểu diễn văn bản  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cách biến câu/đoạn văn thành vector và dùng các vector đó để tìm nội dung liên quan.

Một hệ thống tìm kiếm từ khóa thường hoạt động tốt khi truy vấn và tài liệu dùng cùng từ ngữ. Nhưng người dùng có thể hỏi “cách khôi phục mật khẩu” trong khi tài liệu viết “đặt lại thông tin đăng nhập”. Hai cụm từ khác nhau nhưng ý nghĩa gần nhau. **Sentence embedding** biểu diễn câu hoặc đoạn văn thành một vector dense có kích thước cố định, với mục tiêu đưa những nội dung tương tự về gần nhau trong không gian vector. **Semantic retrieval** dùng các vector này để tìm những tài liệu phù hợp với ý nghĩa truy vấn, kể cả khi từ ngữ không trùng khớp hoàn toàn.

Để xây dựng hệ thống tốt, cần hiểu cách pooling token embeddings thành một vector câu, cách huấn luyện bằng contrastive learning, cách tính cosine similarity hoặc dot product, và cách đánh giá chất lượng truy hồi. Trong hệ thống thực tế, embedding model chỉ là một phần của pipeline: cách chia đoạn, lọc metadata, lập chỉ mục, tìm kiếm gần đúng và reranking đều có thể ảnh hưởng kết quả.

Sau bài này, người học có thể:

1. Phân biệt token embedding, sentence embedding và document embedding.
2. Giải thích các cách pooling như CLS, mean pooling và max pooling.
3. Chuẩn hóa vector và tính cosine similarity/dot product.
4. Mô tả contrastive learning, positive pairs, in-batch negatives và hard negatives.
5. Phân biệt bi-encoder, cross-encoder, dense retrieval, sparse retrieval và hybrid retrieval.
6. Xây dựng semantic search đơn giản bằng Sentence Transformers.
7. Đánh giá retrieval bằng Recall@k, Precision@k, MRR và nDCG.
8. Thiết kế quy trình dữ liệu, chunking, indexing và kiểm tra leakage.

## 1. Từ token embedding đến sentence embedding

### 1.1. Token embedding

Mô hình ngôn ngữ thường chuyển văn bản thành token IDs, rồi ánh xạ từng token sang một vector:

\[
X=[x_1,x_2,\ldots,x_L]\in\mathbb R^{L\times d}.
\]

Trong đó \(L\) là số token và \(d\) là chiều hidden representation. Một Transformer contextualize các vector này bằng self-attention và feed-forward layers. Vì vậy, biểu diễn của một token phụ thuộc vào ngữ cảnh xung quanh.

Ví dụ từ “đá” có thể chỉ vật liệu, hành động đá bóng hoặc viên đá. Token embedding sau các tầng Transformer có thể phản ánh ngữ cảnh câu, giúp phân biệt những nghĩa khác nhau.

### 1.2. Sentence embedding

Sentence embedding là một vector cố định biểu diễn toàn bộ câu:

\[
e_s\in\mathbb R^d.
\]

Một câu có thể dài ngắn khác nhau nhưng embedding thường có cùng số chiều. Điều này giúp lưu vector trong index và so sánh nhanh với truy vấn.

Sentence embedding thường được học để giữ lại thông tin hữu ích cho một mục tiêu, chẳng hạn:

- Độ tương đồng ngữ nghĩa giữa hai câu.
- Tìm đoạn tài liệu trả lời một truy vấn.
- Gom cụm các câu cùng chủ đề.
- Phát hiện câu trùng lặp hoặc paraphrase.
- Phân loại hoặc gợi ý nội dung dựa trên vector.

Một embedding không phải bản sao đầy đủ của câu. Nó là biểu diễn nén, nên một số chi tiết như thứ tự, con số, phủ định hoặc tên riêng có thể bị mất nếu mô hình và dữ liệu huấn luyện không học đủ tốt.

### 1.3. Document embedding

Document embedding biểu diễn một tài liệu dài bằng vector. Có thể tạo bằng cách:

- Encode toàn bộ tài liệu nếu model hỗ trợ độ dài đó.
- Chia tài liệu thành các chunk rồi encode từng chunk.
- Tổng hợp embedding của các chunk bằng pooling hoặc một mô hình cấp tài liệu.

Trong semantic retrieval, index từng chunk thường hữu ích hơn một vector duy nhất cho cả tài liệu dài, vì truy vấn có thể liên quan đến một phần nhỏ. Tuy nhiên, chunking quá nhỏ làm mất ngữ cảnh; chunk quá lớn làm embedding trộn nhiều chủ đề.

### 1.4. Ba mức biểu diễn

| Mức | Đầu vào | Đầu ra | Mục đích thường gặp |
|---|---|---|---|
| Token embedding | Một token trong ngữ cảnh | Vector cho từng token | Language modeling, tagging |
| Sentence embedding | Một câu hoặc đoạn ngắn | Một vector cố định | Similarity, semantic search |
| Document/chunk embedding | Tài liệu hoặc đoạn tài liệu | Một vector cho mỗi đơn vị | Retrieval, clustering, recommendation |

## 2. Tạo sentence embedding bằng pooling

Transformer thường trả về hidden states cho mọi token:

\[
H\in\mathbb R^{B\times L\times d}.
\]

Ta cần chuyển chiều sequence thành một vector cho mỗi mẫu. Pooling là một cách phổ biến để thực hiện việc này.

### 2.1. CLS pooling

Một số mô hình thêm token đặc biệt CLS ở đầu chuỗi. Vector tại vị trí CLS được dùng làm đại diện toàn câu:

\[
e_s=H_{\mathrm{CLS}}.
\]

Ưu điểm:

- Đơn giản, chỉ lấy một vector.
- Có thể phù hợp nếu mô hình được huấn luyện để CLS mang thông tin toàn chuỗi.

Hạn chế:

- Không phải mọi encoder đều học CLS như sentence representation tốt.
- Nếu model không được fine-tune cho sentence-level objective, CLS có thể không phản ánh tốt độ tương đồng ngữ nghĩa.

Không nên mặc định lấy CLS từ bất kỳ Transformer nào cũng tạo ra sentence embedding chất lượng.

### 2.2. Mean pooling có mask

Mean pooling lấy trung bình các hidden states của token hợp lệ:

\[
e_s=\frac{\sum_{i=1}^{L}m_i h_i}{\sum_{i=1}^{L}m_i},
\]

trong đó \(m_i=1\) nếu token hợp lệ và \(m_i=0\) nếu là padding.

Mask rất quan trọng. Nếu tính cả padding vào trung bình, embedding của câu ngắn có thể bị kéo về một hướng khác chỉ vì batch được padding đến độ dài dài hơn.

### 2.3. Max pooling

Max pooling lấy giá trị lớn nhất theo từng chiều:

\[
(e_s)_j=\max_{i:m_i=1}(h_i)_j.
\]

Phương pháp này giữ lại tín hiệu mạnh nhất trên từng chiều, nhưng các chiều có thể lấy thông tin từ những token khác nhau. Vì vậy vector tổng hợp không nhất thiết tương ứng với một trạng thái token thực tế.

### 2.4. Weighted pooling và pooling học được

Có thể học trọng số \(\alpha_i\) cho từng token:

\[
e_s=\sum_i\alpha_i h_i,\qquad
\alpha_i\ge0,\quad\sum_i\alpha_i=1.
\]

Trọng số có thể dựa trên attention hoặc một scoring network. Cách này linh hoạt hơn mean pooling nhưng thêm tham số và có nguy cơ overfit theo tập huấn luyện.

### 2.5. So sánh pooling

| Cách pooling | Cách tạo vector | Điểm mạnh | Hạn chế |
|---|---|---|---|
| CLS | Lấy hidden state CLS | Rẻ, đơn giản | Phụ thuộc cách pretrain/fine-tune |
| Mean | Trung bình token hợp lệ | Ổn định, dễ triển khai | Có thể làm loãng token quan trọng |
| Max | Max theo từng chiều | Giữ tín hiệu nổi bật | Có thể nhạy với activation ngoại lệ |
| Weighted | Trung bình có trọng số | Học được token quan trọng | Thêm độ phức tạp |

Pooling phải phù hợp với cách mô hình được huấn luyện. Khi dùng một checkpoint sentence embedding có sẵn, hãy giữ đúng pooling configuration đi kèm checkpoint thay vì tự thay đổi mà không đánh giá.

## 3. Chuẩn hóa embedding và độ tương đồng

### 3.1. L2 normalization

Với vector \(e\), chuẩn L2 là:

\[
\|e\|_2=\sqrt{\sum_{j=1}^{d}e_j^2}.
\]

Vector chuẩn hóa:

\[
\hat e=\frac{e}{\|e\|_2+\epsilon}.
\]

Sau chuẩn hóa, vector có độ dài xấp xỉ 1. Hằng số \(\epsilon\) tránh chia cho 0 nếu vector rỗng hoặc có norm quá nhỏ.

### 3.2. Cosine similarity

Độ tương đồng cosine:

\[
\mathrm{cos}(u,v)=
\frac{u^\top v}{\|u\|_2\|v\|_2}.
\]

Cosine đo góc giữa hai vector, không phụ thuộc trực tiếp vào độ lớn tuyệt đối của chúng. Giá trị thường nằm trong \([-1,1]\), dù một số embedding model có phân phối thực tế tập trung ở một khoảng hẹp hơn.

### 3.3. Dot product

Dot product:

\[
s(u,v)=u^\top v.
\]

Nếu cả hai vector đã L2-normalize, dot product bằng cosine similarity:

\[
\hat u^\top\hat v=\mathrm{cos}(u,v).
\]

Nếu không normalize, dot product phụ thuộc cả hướng và norm. Điều đó có thể có chủ đích nếu model được huấn luyện với dot-product scoring; không nên tự normalize checkpoint mà không kiểm tra cách model được train và cách index được xây dựng.

### 3.4. Euclidean distance

Khoảng cách Euclidean:

\[
d(u,v)=\|u-v\|_2.
\]

Với hai vector đã L2-normalize:

\[
\|\hat u-\hat v\|_2^2
=2-2\hat u^\top\hat v.
\]

Do đó, trên các vector unit-normalized, xếp hạng theo cosine giảm dần tương đương xếp hạng theo Euclidean distance tăng dần.

### 3.5. Ví dụ tính similarity

Giả sử các vector đã chuẩn hóa:

\[
q=[1,0],\quad
d_1=[0{,}8,0{,}6],\quad
d_2=[0,1].
\]

Khi đó:

\[
q^\top d_1=0{,}8,\qquad q^\top d_2=0.
\]

Truy vấn gần \(d_1\) hơn theo cosine. Nếu tài liệu \(d_1\) nói “đặt lại mật khẩu” và truy vấn là “khôi phục mật khẩu”, đây là ví dụ minh họa cho việc tìm theo ý nghĩa thay vì chỉ khớp chuỗi từ. Vector giả định ở đây chỉ nhằm minh họa phép tính, không phải embedding đo từ một model thực.

### 3.6. Similarity không phải xác suất liên quan

Cosine 0,8 không có nghĩa tài liệu đúng với xác suất 80%. Similarity chủ yếu dùng để xếp hạng trong không gian embedding. Ngưỡng similarity cần được hiệu chỉnh trên validation theo loại dữ liệu và mục tiêu ứng dụng.

Hai truy vấn khác nhau có thể có phân phối score khác nhau. Một threshold cố định có thể giữ quá nhiều tài liệu cho truy vấn này nhưng bỏ mất tài liệu phù hợp cho truy vấn khác.

## 4. Huấn luyện sentence embedding bằng contrastive learning

### 4.1. Positive pair và negative pair

Contrastive learning học không gian embedding bằng cách kéo các cặp có quan hệ mong muốn lại gần nhau và đẩy các cặp không liên quan ra xa.

Ví dụ positive pair:

- “Làm sao đổi mật khẩu tài khoản?”
- “Hướng dẫn đặt lại mật khẩu.”

Ví dụ negative pair:

- “Làm sao đổi mật khẩu tài khoản?”
- “Cách trồng cây cà chua.”

Positive/negative không chỉ dựa vào từ giống nhau. Nhãn quan hệ phải phản ánh mục tiêu retrieval. Hai câu có thể cùng chủ đề nhưng không trả lời cùng một truy vấn; coi mọi câu cùng chủ đề là positive có thể làm embedding mất khả năng phân biệt chi tiết.

### 4.2. Bi-encoder

Bi-encoder encode hai văn bản độc lập:

\[
u=f_\theta(q),\qquad v=f_\theta(d).
\]

Sau đó tính similarity giữa hai vector. Có thể dùng cùng encoder cho query và document (shared weights), hoặc dùng hai encoder riêng nếu cần thích nghi hai miền văn bản khác nhau.

Ưu điểm:

- Mỗi document chỉ cần encode một lần rồi lưu vào index.
- Truy vấn mới chỉ cần encode một lần.
- Tìm kiếm gần nhất có thể tăng tốc bằng vector index.

Hạn chế:

- Query và document được encode riêng, không tương tác token-level trong lúc tính điểm.
- Các khác biệt tinh tế như phủ định, con số hoặc điều kiện có thể khó nắm nếu embedding model không học tốt.

### 4.3. Contrastive objective dạng InfoNCE

Trong batch có \(N\) cặp query-document đúng \((q_i,d_i)\). Mỗi query dùng document cùng chỉ số làm positive; các document khác trong batch được dùng như negatives.

Similarity logits:

\[
s_{ij}=\frac{\mathrm{sim}(f(q_i),g(d_j))}{\tau},
\]

trong đó \(\tau>0\) là temperature. Loss theo chiều query-to-document:

\[
\mathcal L_{q\rightarrow d}
=-\frac1N\sum_{i=1}^{N}
\log\frac{\exp(s_{ii})}
{\sum_{j=1}^{N}\exp(s_{ij})}.
\]

Mô hình tăng score của positive so với các document khác trong batch. Có thể thêm chiều document-to-query:

\[
\mathcal L_{d\rightarrow q}
=-\frac1N\sum_{i=1}^{N}
\log\frac{\exp(s_{ii})}
{\sum_{j=1}^{N}\exp(s_{ji})},
\]

và dùng loss đối xứng:

\[
\mathcal L=\frac12
(\mathcal L_{q\rightarrow d}+\mathcal L_{d\rightarrow q}).
\]

### 4.4. Temperature

Temperature \(\tau\) điều chỉnh độ sắc của phân phối softmax:

- \(\tau\) nhỏ làm khác biệt similarity được khuếch đại, softmax nhọn hơn.
- \(\tau\) lớn làm phân phối mềm hơn.

Temperature ảnh hưởng gradient và độ khó phân biệt positive/negative. Không có một giá trị tối ưu cho mọi dataset; cần chọn theo cấu hình huấn luyện và validation.

### 4.5. In-batch negatives

Với batch gồm nhiều cặp positive, mỗi document của cặp khác có thể làm negative cho query hiện tại. Cách này tạo nhiều negative mà không cần gán nhãn từng cặp âm riêng.

Ưu điểm:

- Tăng số negative theo batch size.
- Tận dụng tính toán ma trận similarity.
- Đơn giản trong huấn luyện bi-encoder.

Rủi ro:

- Một document trong batch có thể thực ra cũng liên quan đến query khác.
- Negative giả (*false negative*) làm mô hình đẩy hai nội dung liên quan ra xa.
- Batch lớn tốn bộ nhớ và có thể làm phân phối negatives khó hơn.

Nếu có nhiều positive cho một query, cần dùng objective hỗ trợ multi-positive hoặc loại các positive khác khỏi tập negatives. Không nên mặc định mọi phần tử ngoài đường chéo đều là negative đúng.

### 4.6. Hard negatives

Hard negative là tài liệu có vẻ liên quan theo chủ đề hoặc từ khóa nhưng không trả lời đúng truy vấn. Ví dụ:

- Query: “Cách khôi phục mật khẩu khi mất email?”
- Positive: “Quy trình xác minh danh tính và đặt lại mật khẩu khi không còn email.”
- Hard negative: “Cách đổi mật khẩu khi vẫn truy cập được email.”

Hard negatives giúp model học phân biệt tinh tế hơn. Nhưng nếu negative thực chất trả lời một phần hoặc hoàn toàn đúng, nó trở thành false negative và làm suy giảm chất lượng embedding.

### 4.7. Các dạng dữ liệu huấn luyện

| Dạng dữ liệu | Ví dụ | Objective thường dùng |
|---|---|---|
| Positive pairs | Paraphrase, query-document đúng | Contrastive / ranking |
| Triplets | Anchor, positive, negative | Triplet loss |
| Query-positive-negative | Truy vấn, tài liệu đúng, hard negative | Ranking loss |
| Similarity labels | Cặp câu kèm điểm tương đồng | Regression/ranking |
| NLI pairs | Entailment, contradiction, neutral | Contrastive hoặc classification |

Nguồn dữ liệu cần khớp mục tiêu sử dụng. Mô hình tốt cho semantic textual similarity chưa chắc là mô hình tốt nhất cho truy hồi query-to-passage.

## 5. Triplet loss và ranking objective

### 5.1. Triplet loss

Một triplet gồm anchor \(a\), positive \(p\) và negative \(n\). Với khoảng cách \(d\):

\[
\mathcal L_{\mathrm{triplet}}
=\max(0,d(a,p)-d(a,n)+m),
\]

trong đó \(m>0\) là margin. Mục tiêu là positive gần anchor hơn negative ít nhất một khoảng margin.

Với cosine similarity, có thể viết dạng tương đương theo similarity: positive cần có score cao hơn negative một margin nhất định.

### 5.2. Pairwise ranking loss

Một dạng logistic ranking loss:

\[
\mathcal L=\log\left(
1+\exp(-(s(q,d^+)-s(q,d^-)))
\right).
\]

Loss phạt khi positive không được xếp cao hơn negative. Dạng này phù hợp với dữ liệu query-positive-negative.

### 5.3. Chọn loss theo dữ liệu

Không có loss duy nhất tốt nhất:

- InfoNCE phù hợp với batch pairs và in-batch negatives.
- Triplet loss rõ ràng khi có triplets được chọn tốt.
- Pairwise ranking trực tiếp học thứ tự positive/negative.
- Regression phù hợp khi có nhãn similarity có ý nghĩa và được kiểm định.

Chất lượng negative mining, tính đúng của nhãn và cách xây split thường quan trọng không kém lựa chọn loss.

## 6. Ví dụ huấn luyện contrastive bằng PyTorch

### 6.1. Tính symmetric InfoNCE từ hai batch embedding

Đoạn mã sau giả định query_embeddings và document_embeddings đã được encoder tạo ra, hai tensor có cùng số mẫu và cùng chiều:

~~~python
import torch
import torch.nn.functional as F

def symmetric_infonce(
    query_embeddings,
    document_embeddings,
    temperature=0.05,
):
    if query_embeddings.shape != document_embeddings.shape:
        raise ValueError("Query and document batch shapes must match")
    if temperature <= 0:
        raise ValueError("temperature must be positive")

    q = F.normalize(query_embeddings, p=2, dim=-1)
    d = F.normalize(document_embeddings, p=2, dim=-1)
    logits = q @ d.T
    logits = logits / temperature

    labels = torch.arange(
        logits.size(0), device=logits.device
    )
    loss_q_to_d = F.cross_entropy(logits, labels)
    loss_d_to_q = F.cross_entropy(logits.T, labels)
    return 0.5 * (loss_q_to_d + loss_d_to_q)

q = torch.randn(8, 384, requires_grad=True)
d = torch.randn(8, 384, requires_grad=True)
loss = symmetric_infonce(q, d, temperature=0.05)
loss.backward()
print(float(loss))
~~~

Trong ví dụ này, cặp cùng chỉ số là positive và mọi cặp khác trong batch được coi là negative. Đây là giả định quan trọng. Nếu batch có nhiều positive hợp lệ hoặc false negatives, cần điều chỉnh labels/mask loss.

### 6.2. Một training step khái quát

~~~python
query_embeddings = query_encoder(query_tokens)
document_embeddings = document_encoder(document_tokens)

loss = symmetric_infonce(
    query_embeddings,
    document_embeddings,
    temperature=0.05,
)

optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()
~~~

Đoạn này minh họa thứ tự huấn luyện. query_encoder, document_encoder, query_tokens, document_tokens và optimizer phải được khởi tạo từ pipeline dữ liệu thật. Với shared encoder, hai biến encoder có thể trỏ đến cùng module; khi đó chỉ tạo optimizer cho cùng tập tham số một lần.

### 6.3. Theo dõi quá trình học

Nên log:

- Training loss và validation retrieval metrics.
- Mean positive similarity và mean negative similarity.
- Tỷ lệ positive được xếp hạng top-1/top-k.
- Norm embedding trước/sau normalization.
- Tỷ lệ false negatives phát hiện qua kiểm tra dữ liệu.
- Hiệu quả theo ngôn ngữ, lớp truy vấn và độ dài tài liệu.

Training loss giảm không bảo đảm Recall@k trên truy vấn thực tế tăng. Validation phải dùng cách truy hồi và tập corpus gần với production.

## 7. Bi-encoder và cross-encoder

### 7.1. Bi-encoder cho truy hồi quy mô lớn

Bi-encoder encode query và document độc lập:

\[
e_q=f(q),\qquad e_d=g(d).
\]

Điểm số được tính sau khi encode, ví dụ cosine hoặc dot product. Vì document embeddings có thể được tính trước, hệ thống có thể lưu chúng trong vector index.

Bi-encoder phù hợp cho giai đoạn lấy candidate từ corpus lớn. Chất lượng phụ thuộc việc embedding riêng lẻ đã giữ đủ tín hiệu cần thiết cho so khớp hay chưa.

### 7.2. Cross-encoder cho reranking

Cross-encoder nhận cặp query-document cùng lúc:

\[
s(q,d)=h_\theta([q;d]).
\]

Mô hình có thể dùng cross-attention giữa token của query và document, nên tương tác chi tiết hơn. Nhưng mỗi cặp cần một lượt inference; không thể encode document một lần rồi tái sử dụng vector độc lập như bi-encoder.

Vì vậy, cross-encoder thường rerank một tập candidate nhỏ do bi-encoder hoặc sparse retrieval tìm trước.

### 7.3. So sánh

| Tiêu chí | Bi-encoder | Cross-encoder |
|---|---|---|
| Input model | Query và document riêng | Query-document cùng lúc |
| Tương tác token | Không tương tác trực tiếp giữa hai văn bản khi encode | Có tương tác chéo |
| Index trước | Có thể lưu document embeddings | Không thể cache score cho mọi query |
| Tốc độ trên corpus lớn | Phù hợp retrieval | Tốn kém nếu chạy toàn corpus |
| Vai trò | Candidate retrieval | Reranking chất lượng cao |

### 7.4. Pipeline hai giai đoạn

~~~mermaid
flowchart TD
    Q["User query"] --> E["Query encoder"]
    E --> V["Dense vector search"]
    I["Precomputed document embeddings"] --> V
    V --> C["Top-k candidates"]
    Q --> R["Cross-encoder reranker"]
    C --> R
    R --> O["Ranked results"]
~~~

Giai đoạn đầu ưu tiên recall: lấy đủ tài liệu liên quan. Giai đoạn reranking ưu tiên thứ tự chính xác trong tập candidate. Nếu tài liệu đúng không lọt vào top-k candidate, cross-encoder không thể phục hồi nó.

## 8. Dense retrieval, sparse retrieval và hybrid retrieval

### 8.1. Sparse retrieval

Sparse retrieval biểu diễn văn bản bằng vector thưa hoặc cấu trúc term statistics. BM25 là phương pháp phổ biến, xếp hạng dựa trên mức khớp từ và độ quan trọng của term trong corpus.

Ưu điểm:

- Tốt với tên riêng, mã lỗi, số hiệu, từ khóa hiếm.
- Dễ giải thích vì có thể xem term matching.
- Không cần model embedding lớn để tạo index.

Hạn chế:

- Khó tìm paraphrase nếu không có từ trùng.
- Có thể bỏ lỡ quan hệ ngữ nghĩa giữa các cách diễn đạt.

### 8.2. Dense retrieval

Dense retrieval encode query và document thành vector dense rồi tìm nearest neighbors.

Ưu điểm:

- Có thể tìm nội dung cùng nghĩa dù cách dùng từ khác nhau.
- Hữu ích với câu hỏi tự nhiên và paraphrase.
- Có thể học theo cặp query-document của miền ứng dụng.

Hạn chế:

- Có thể kém với mã định danh, tên riêng hoặc con số chính xác.
- Tốn chi phí tạo embedding và lưu vector.
- Kết quả khó giải thích trực tiếp hơn lexical matching.

### 8.3. Hybrid retrieval

Hybrid retrieval kết hợp sparse và dense results. Ví dụ:

1. BM25 lấy candidate theo từ khóa.
2. Dense search lấy candidate theo ngữ nghĩa.
3. Hợp nhất danh sách, bỏ duplicate.
4. Rerank bằng cross-encoder hoặc rank fusion.

Một cách hợp nhất đơn giản là Reciprocal Rank Fusion (RRF):

\[
\mathrm{RRF}(d)=
\sum_{r\in\mathcal R}
\frac{1}{k_0+\mathrm{rank}_r(d)},
\]

trong đó \(\mathcal R\) là các danh sách xếp hạng và \(k_0\) là hằng số làm giảm ảnh hưởng của thứ hạng rất cao. RRF không yêu cầu score BM25 và cosine cùng thang đo.

### 8.4. Khi nào dùng phương pháp nào?

| Đặc điểm truy vấn | Ưu tiên thử |
|---|---|
| Mã lỗi, số hợp đồng, SKU, tên riêng chính xác | Sparse hoặc hybrid |
| Câu hỏi diễn đạt tự nhiên, paraphrase | Dense hoặc hybrid |
| Vừa cần khớp từ chính xác vừa cần ngữ nghĩa | Hybrid |
| Candidate ít, yêu cầu phân biệt rất tinh tế | Cross-encoder reranking |
| Corpus lớn, latency thấp | Bi-encoder + ANN index, có thể thêm sparse |

Đây là điểm bắt đầu cho thí nghiệm, không phải quy tắc cứng. Hãy đo theo phân phối truy vấn thật.

## 9. Quy trình semantic retrieval từ dữ liệu đến kết quả

### 9.1. Chuẩn bị corpus

Mỗi document/chunk nên có:

- ID ổn định.
- Nội dung văn bản.
- Metadata như nguồn, tiêu đề, quyền truy cập, thời gian, loại tài liệu.
- Phiên bản hoặc timestamp để cập nhật.
- Thông tin liên kết về tài liệu gốc và vị trí chunk.

Không nên chỉ lưu vector mà bỏ metadata. Khi trả kết quả, hệ thống cần biết chunk thuộc tài liệu nào và người dùng có quyền truy cập hay không.

### 9.2. Làm sạch và chuẩn hóa văn bản

Các thao tác thường gặp:

- Chuẩn hóa khoảng trắng và ký tự điều khiển.
- Giữ nguyên số liệu, mã định danh, tên riêng và dấu phủ định.
- Loại nội dung boilerplate lặp lại nếu không mang giá trị truy hồi.
- Xử lý HTML/PDF extraction và kiểm tra lỗi OCR.
- Giữ tiêu đề hoặc breadcrumb nếu chúng giúp hiểu ngữ cảnh chunk.

Không nên xóa dấu câu, stop words hoặc số liệu một cách máy móc. Những chi tiết đó có thể quyết định ý nghĩa: “không được phép” khác “được phép”; “phiên bản 2” khác “phiên bản 3”.

### 9.3. Chunking

Tài liệu dài thường được chia thành các đoạn nhỏ:

- Theo heading/section nếu cấu trúc tài liệu rõ.
- Theo câu hoặc đoạn văn để giữ ranh giới ngữ nghĩa.
- Theo token budget nếu model có giới hạn chiều dài.
- Có thể overlap một phần giữa hai chunk để giữ ngữ cảnh ở ranh giới.

Chunking cần cân bằng:

- Quá ngắn: mất ngữ cảnh, nhiều chunk thiếu chủ ngữ hoặc điều kiện.
- Quá dài: trộn nhiều chủ đề, embedding khó đại diện một ý cụ thể.
- Overlap quá lớn: tăng index size và duplicate retrieval.

Không có kích thước chunk tối ưu chung. Hãy thử nhiều cấu hình trên tập truy vấn validation và đánh giá cả recall lẫn latency.

### 9.4. Encode và lập chỉ mục

Pipeline offline:

1. Đọc tài liệu và chia chunk.
2. Encode từng chunk bằng document encoder.
3. Áp dụng normalization theo scoring contract.
4. Ghi vector cùng chunk ID và metadata.
5. Xây ANN index nếu corpus đủ lớn.
6. Lưu model version, tokenizer, pooling và normalization config.

Pipeline online:

1. Nhận query và áp đúng preprocessing/prompt.
2. Encode query bằng query encoder tương ứng.
3. Tìm top-k vector gần nhất.
4. Áp metadata/permission filters.
5. Có thể hợp nhất với sparse candidates.
6. Rerank và trả kết quả cùng nguồn trích dẫn.

### 9.5. Sơ đồ tổng thể

~~~mermaid
flowchart TD
    D["Documents"] --> C["Clean and chunk"]
    C --> DE["Document encoder"]
    DE --> N["Normalize / version"]
    N --> IX["Vector index + metadata"]
    Q["Query"] --> QP["Query preprocessing"]
    QP --> QE["Query encoder"]
    QE --> S["Nearest-neighbor search"]
    IX --> S
    S --> F["Filter / merge candidates"]
    F --> RR["Optional reranker"]
    RR --> R["Ranked chunks with source IDs"]
~~~

## 10. ANN index và vector database

### 10.1. Exact nearest-neighbor search

Với corpus có \(N\) vector, mỗi vector có chiều \(d\), exact search tính similarity query với toàn bộ vector:

\[
O(Nd)
\]

cho một query (bỏ qua chi phí encode). Cách này dễ triển khai và hữu ích cho corpus nhỏ hoặc benchmark, nhưng chậm khi \(N\) lớn.

### 10.2. Approximate nearest neighbors

Approximate Nearest Neighbor (ANN) index tìm các vector gần đúng với chi phí thấp hơn bằng cách không so sánh toàn bộ vector trong mọi truy vấn.

Một số họ kỹ thuật:

- **HNSW:** đồ thị nhiều tầng giúp đi qua các vùng vector để tìm neighbor.
- **IVF:** phân cụm vector thành các inverted lists và chỉ tìm trong một số cụm.
- **Product Quantization (PQ):** nén vector bằng cách lượng tử hóa các subspaces.

ANN có trade-off giữa recall của nearest neighbors, latency, bộ nhớ và thời gian xây index. Cần đo recall ANN so với exact search trên một tập query mẫu.

### 10.3. Vector database

Vector database thường cung cấp:

- Lưu vector và metadata.
- Similarity search hoặc ANN search.
- Metadata filtering.
- Upsert/delete và quản lý collection.
- Phân vùng, replication và API phục vụ ứng dụng.

Chọn vector database cần xem quy mô corpus, tần suất cập nhật, filter phức tạp, độ trễ, backup và vận hành. Không phải cứ dùng vector database là retrieval tự tốt hơn; chất lượng embedding, chunking và dữ liệu vẫn là yếu tố quyết định.

### 10.4. ANN recall và retrieval recall

Hai khái niệm khác nhau:

- ANN recall đo index gần đúng có tìm lại được những neighbor gần nhất theo exact vector scoring hay không.
- Task retrieval recall đo hệ thống có tìm được tài liệu thực sự liên quan theo ground truth hay không.

ANN recall cao không đảm bảo semantic retrieval tốt nếu embedding model xếp sai tài liệu. Ngược lại, embedding tốt có thể bị giảm hiệu quả nếu ANN search cấu hình quá chặt hoặc filter làm mất candidate.

## 11. Sentence Transformers: encode và tìm kiếm

### 11.1. Encode văn bản

Ví dụ dưới đây minh họa cách dùng Sentence Transformers với một model đa ngôn ngữ. Cần chọn checkpoint đã được đánh giá trên ngôn ngữ và loại truy vấn của ứng dụng:

~~~python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer(
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

documents = [
    "Hướng dẫn đặt lại mật khẩu tài khoản.",
    "Quy trình hoàn tiền đơn hàng.",
    "Cách cập nhật địa chỉ giao hàng.",
]

document_embeddings = model.encode(
    documents,
    convert_to_tensor=True,
    normalize_embeddings=True,
)

print(document_embeddings.shape)
~~~

Model ID ở đây là ví dụ checkpoint đa ngôn ngữ. Trước khi dùng cho production, cần kiểm tra license, phiên bản, chất lượng tiếng Việt trên tập validation riêng và đúng giới hạn chiều dài.

### 11.2. Semantic search

~~~python
from sentence_transformers import util

query = "Tôi quên mật khẩu và muốn khôi phục tài khoản."
query_embedding = model.encode(
    query,
    convert_to_tensor=True,
    normalize_embeddings=True,
)

hits = util.semantic_search(
    query_embedding,
    document_embeddings,
    top_k=3,
)[0]

for hit in hits:
    print(
        hit["score"],
        documents[hit["corpus_id"]],
    )
~~~

Ví dụ này dùng exact similarity search trên danh sách nhỏ. Với corpus lớn, cần dùng ANN/vector index; không nên tải toàn bộ vector lên bộ nhớ ứng dụng nếu quy mô vượt giới hạn.

### 11.3. Encode batch

~~~python
embeddings = model.encode(
    documents,
    batch_size=32,
    convert_to_numpy=True,
    normalize_embeddings=True,
    show_progress_bar=True,
)
~~~

Batch encoding thường hiệu quả hơn encode từng document một. Có thể cần điều chỉnh batch size theo chiều dài token, GPU memory và throughput. Tài liệu dài cần chunk trước khi encode.

### 11.4. Query/document prompts

Một số embedding models được huấn luyện bất đối xứng cho retrieval và yêu cầu tiền tố/prompt khác nhau, ví dụ query prompt và passage prompt. Khi model có hướng dẫn cụ thể:

- Dùng đúng query instruction cho truy vấn.
- Dùng đúng document/passage instruction cho corpus.
- Giữ nguyên cách encode giữa lần build index và lần query.

Không tự thêm tiền tố như “query:” hoặc “passage:” cho mọi model. Chỉ dùng nếu model card/training recipe yêu cầu; sai prompt có thể làm lệch embedding space.

## 12. Đánh giá chất lượng semantic retrieval

### 12.1. Ground truth relevance

Để đánh giá retrieval, mỗi query cần một tập document/chunk liên quan đã được gán nhãn. Có thể dùng:

- Binary relevance: liên quan hoặc không liên quan.
- Graded relevance: nhiều mức, ví dụ 0 = không liên quan, 1 = hữu ích một phần, 2 = trả lời tốt, 3 = trả lời trực tiếp và đầy đủ.

Nhãn nên được tạo theo tiêu chí rõ ràng và có kiểm tra nhất quán giữa người gán nhãn. Nếu ground truth thiếu tài liệu liên quan, metric recall có thể bị đánh giá thấp hoặc hệ thống bị phạt sai.

### 12.2. Precision@k

Precision@k là tỷ lệ kết quả liên quan trong top-k:

\[
P@k=\frac{\#\text{relevant items in top-k}}{k}.
\]

Metric này hữu ích khi người dùng chỉ xem vài kết quả đầu. Nếu có ít hơn k kết quả được trả về, cần thống nhất cách xử lý mẫu số theo evaluator.

### 12.3. Recall@k

Recall@k đo tỷ lệ tài liệu liên quan được tìm thấy trong top-k:

\[
R@k=\frac{\#\text{relevant items in top-k}}
{\#\text{all relevant items}}.
\]

Recall@k đặc biệt quan trọng ở giai đoạn candidate retrieval. Nếu tài liệu đúng không xuất hiện trong candidate set, reranker phía sau không thể xếp nó lên đầu.

### 12.4. Mean Reciprocal Rank (MRR)

MRR đánh giá vị trí của kết quả liên quan đầu tiên:

\[
\mathrm{RR}(q)=
\begin{cases}
1/r_q,&\text{nếu kết quả liên quan đầu tiên ở hạng }r_q\\
0,&\text{nếu không tìm thấy}
\end{cases}
\]

\[
\mathrm{MRR}=\frac1{|Q|}\sum_{q\in Q}\mathrm{RR}(q).
\]

MRR phù hợp khi một kết quả đúng đầu tiên có giá trị lớn, chẳng hạn truy vấn hỏi một câu hỏi có một tài liệu trả lời chính.

### 12.5. nDCG@k

Normalized Discounted Cumulative Gain hỗ trợ relevance có nhiều mức. Một dạng gain thường dùng:

\[
\mathrm{DCG@k}
=\sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}.
\]

Chuẩn hóa theo thứ tự lý tưởng:

\[
\mathrm{nDCG@k}=
\frac{\mathrm{DCG@k}}{\mathrm{IDCG@k}}.
\]

nDCG thưởng cho tài liệu có relevance cao xuất hiện ở thứ hạng đầu. Cần xác định gain function và cách xử lý query không có tài liệu liên quan.

### 12.6. Ví dụ metric

Một query có 4 tài liệu liên quan trong corpus. Top-5 hệ thống trả về có nhãn relevance:

\[
[3,0,2,0,1].
\]

Khi đó:

- Precision@5 \(=3/5=0{,}6\), vì có ba tài liệu được xem là relevant.
- Recall@5 \(=3/4=0{,}75\).
- Reciprocal Rank \(=1\), vì tài liệu liên quan đầu tiên ở hạng 1.
- nDCG@5 cần tính DCG từ các mức relevance [3,0,2,0,1] rồi chia IDCG của thứ tự relevance lý tưởng.

Ví dụ này giả định relevance > 0 được xem là relevant cho Precision/Recall. Với ứng dụng khác, có thể chỉ xem mức 2 hoặc 3 là relevant; quy tắc phải được ghi rõ.

### 12.7. Đánh giá theo query và phân khúc

Không chỉ báo một số trung bình toàn tập. Nên chia theo:

- Ngôn ngữ và kiểu diễn đạt.
- Truy vấn ngắn/dài, câu hỏi đầy đủ/cụm từ khóa.
- Truy vấn có mã, tên riêng, số liệu.
- Chủ đề, loại tài liệu và nguồn.
- Tài liệu mới/cũ.
- Truy vấn có nhiều đáp án hợp lệ.
- Nhóm truy vấn khó hoặc có nhãn không chắc chắn.

Macro average theo query giúp mỗi query có trọng số như nhau; micro aggregation có thể bị chi phối bởi query có nhiều nhãn liên quan. Cần ghi rõ cách tổng hợp.

## 13. Thiết kế benchmark retrieval không leakage

### 13.1. Tách query và document theo mục tiêu

Một benchmark retrieval nên mô phỏng cách hệ thống sẽ hoạt động:

- Corpus tài liệu được cố định theo snapshot.
- Query validation/test không trùng hoặc paraphrase gần như nguyên văn query train.
- Tài liệu test không bị lẫn bản sao hoặc phiên bản rò rỉ của positive trong train nếu điều đó làm benchmark quá dễ.
- Với dữ liệu thời gian, cân nhắc temporal split: train trên dữ liệu cũ, test trên dữ liệu mới.

### 13.2. Duplicate và near-duplicate

Nếu cùng một đoạn tài liệu xuất hiện ở train và test với ID khác nhau, model có thể ghi nhớ nội dung thay vì học khả năng tổng quát. Cần deduplicate theo:

- Exact text hash.
- Chuẩn hóa whitespace/case theo policy.
- Similarity hoặc near-duplicate detection cho bản sao chỉnh sửa nhẹ.
- Document family/version nếu tài liệu có nhiều bản phát hành.

Không xóa các bản khác nhau chỉ vì cùng chủ đề; chỉ loại bản sao hoặc quan hệ leakage theo quy tắc đã định.

### 13.3. Negative labels và incomplete judgments

Trong retrieval, một tài liệu không được gán nhãn relevant không nhất thiết là irrelevant. Có thể người gán nhãn chưa xem tài liệu đó. Vì vậy:

- Pool candidates từ nhiều hệ thống để tăng coverage khi gán nhãn.
- Dùng nhiều người đánh giá cho trường hợp khó.
- Ghi rõ quy tắc “unjudged” trong metric.
- Kiểm tra các false negatives của hard-negative mining.

### 13.4. Không dùng test để chọn model hoặc threshold

Dùng train để học, validation để chọn checkpoint/hyperparameter/threshold và test để báo cáo cuối. Nếu liên tục xem test rồi sửa model hoặc index configuration, test đã trở thành một phần của quá trình lựa chọn.

### 13.5. Retrieval benchmark cần cố định corpus

Kết quả Recall@k phụ thuộc corpus. Nếu thay đổi tài liệu, dedup hoặc filter giữa các model, so sánh không còn công bằng. Mỗi benchmark run nên lưu corpus snapshot/version, query set, qrels, chunking, filters và index configuration.

## 14. Reranking và hybrid pipeline

### 14.1. Candidate retrieval cần ưu tiên recall

Bi-encoder thường lấy top-k tương đối rộng, ví dụ vài chục đến vài trăm candidate tùy corpus và latency budget. Chọn k quá nhỏ có thể làm mất tài liệu đúng; chọn k quá lớn làm reranker chậm hơn.

### 14.2. Cross-encoder reranking

Cross-encoder nhận từng cặp query-candidate và trả score. Sau đó sắp xếp lại candidate:

1. Dense hoặc hybrid retrieval lấy candidate.
2. Cross-encoder tính relevance score cho từng cặp.
3. Sắp xếp theo score mới.
4. Trả top-n cho người dùng hoặc bước sinh câu trả lời.

Reranker nên được đánh giá bằng MRR/nDCG và latency. Cần so sánh cả retrieval-only và retrieval-plus-reranking để biết cải thiện đến từ đâu.

### 14.3. Score fusion

Không cộng trực tiếp cosine score và BM25 score nếu chưa chuẩn hóa/calibrate, vì thang điểm khác nhau. RRF là lựa chọn đơn giản dựa trên rank. Các phương pháp fusion học được có thể tốt hơn nếu có đủ dữ liệu relevance labels.

### 14.4. Reranking không sửa được candidate recall thấp

Giả sử tài liệu đúng không có trong top-100 candidate. Dù cross-encoder hoàn hảo, nó vẫn không thể xếp tài liệu đó lên đầu. Vì vậy cần đo:

- Recall@candidate_k trước reranking.
- MRR/nDCG sau reranking.
- Latency tổng pipeline.
- Tỷ lệ truy vấn không có candidate relevant.

## 15. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Câu cùng nghĩa không gần nhau | Model không được train cho sentence similarity/retrieval | Kiểm tra model objective và benchmark domain |
| Câu khác chủ đề nhưng score cao | False negatives, domain mismatch hoặc embedding anisotropy | Xem nearest neighbors và dữ liệu huấn luyện |
| Tài liệu đúng không xuất hiện top-k | Embedding, chunking, query prompt hoặc ANN recall | So sánh exact search với ANN và kiểm tra chunk |
| Truy vấn tiếng Việt kém | Model/recipe ít hỗ trợ tiếng Việt | Đánh giá theo ngôn ngữ, thử checkpoint multilingual |
| Mã lỗi/tên riêng bị bỏ sót | Dense embedding làm yếu exact lexical matching | Bổ sung BM25/hybrid retrieval |
| Chunk trúng chủ đề nhưng thiếu câu trả lời | Chunk quá ngắn hoặc mất tiêu đề/ngữ cảnh | Thử chunk theo section và overlap |
| Kết quả trùng lặp | Overlap lớn, nhiều bản sao tài liệu | Dedup theo document family và collapse theo source |
| Điểm cosine cao nhưng không liên quan | Score không phải xác suất, embedding space chưa phân biệt tốt | Dùng relevance labels, calibration và hard negatives |
| Recall tốt nhưng kết quả đầu kém | Ranking chưa tốt | Thử cross-encoder reranking và theo dõi MRR/nDCG |
| ANN kém hơn exact search | Index search parameters quá thấp hoặc nén mạnh | Đo ANN recall và tăng search effort |
| Kết quả thay đổi sau cập nhật model | Query/doc encoder hoặc normalization không đồng bộ | Version hóa embedding model và rebuild index |
| Rò rỉ dữ liệu đánh giá | Duplicate/near-duplicate giữa split | Dedup và kiểm tra document/query overlap |

## 16. Ví dụ thiết kế semantic search cho kho hướng dẫn

Giả sử kho có 50.000 đoạn hướng dẫn tiếng Việt. Người dùng hỏi: “Tôi không đăng nhập được sau khi đổi điện thoại, phải làm gì?”

Một quy trình có thể là:

1. Chuẩn hóa query nhưng giữ nguyên phủ định và thông tin “đổi điện thoại”.
2. Encode query bằng query encoder của model retrieval.
3. Tìm top-100 chunk bằng dense index.
4. Chạy BM25 để tìm các chunk chứa “đăng nhập”, “đổi điện thoại”, “xác minh”.
5. Hợp nhất candidate bằng RRF và bỏ duplicate theo nguồn.
6. Lọc quyền truy cập và trạng thái tài liệu.
7. Rerank top-50 bằng cross-encoder.
8. Trả top-5 cùng tiêu đề, URL/ID và đoạn trích.

Các điểm cần kiểm tra:

- Chunk có giữ tiêu đề “Đăng nhập trên thiết bị mới” không?
- Tài liệu có yêu cầu xác minh danh tính hoặc mã OTP không?
- Query có bị hiểu nhầm thành đổi mật khẩu không?
- Có tài liệu cũ mô tả quy trình đã ngừng hỗ trợ không?
- Kết quả có nguồn và phiên bản tài liệu rõ ràng không?

Đây là ví dụ quy trình minh họa. Hệ thống thực tế cần đánh giá với query set và qrels được xây từ nhu cầu người dùng.

## 17. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Mean pooling có mask

Một chuỗi có ba hidden vectors hợp lệ:

\[
h_1=[1,0],\quad h_2=[0,2],\quad h_3=[1,1].
\]

Batch được padding thêm hai vị trí với vector bất kỳ. Tính mean pooling đúng khi bỏ padding.

### Bài 2 — Cosine similarity

Cho \(q=[1,0]\), \(d_1=[0; 0{,}6]\) chưa chuẩn hóa và \(d_2=[3,0]\). Tính cosine similarity với q cho từng vector. Vì sao dot product và cosine có thể xếp hạng khác nhau khi không normalize?

### Bài 3 — In-batch negatives

Batch có ba cặp positive \((q_1,d_1),(q_2,d_2),(q_3,d_3)\). Trong InfoNCE chuẩn, với query \(q_1\), document nào là positive và những document nào được coi là negatives? Nêu một tình huống tạo false negative.

### Bài 4 — Chọn bi-encoder hay cross-encoder

Một kho có 2 triệu chunk và yêu cầu trả kết quả trong dưới 300 ms. Vì sao không chạy cross-encoder trên toàn bộ corpus? Đề xuất pipeline phù hợp.

### Bài 5 — Tính Recall@k và MRR

Một query có 5 tài liệu relevant. Top-4 trả về có 3 tài liệu relevant; tài liệu relevant đầu tiên ở hạng 2. Tính Recall@4, Precision@4 và Reciprocal Rank.

### Bài 6 — Chunking

Một tài liệu có ba phần: điều kiện áp dụng, các bước thực hiện và trường hợp ngoại lệ. Vì sao chia mỗi câu thành một chunk có thể làm retrieval kém? Đề xuất cách chunk tốt hơn.

### Bài 7 — Dense và sparse retrieval

Query là “ERR_AUTH_401 sau khi cập nhật app”. Dense search trả các bài cùng chủ đề đăng nhập nhưng không có mã lỗi; BM25 trả một trang chứa chính xác ERR_AUTH_401. Nên kết hợp kết quả như thế nào?

### Bài 8 — ANN recall

Exact search trả về 10 neighbor gần nhất. ANN index tìm được 8 trong số 10 neighbor đó. Tính ANN Recall@10 và giải thích vì sao metric này khác task Recall@10 theo relevance labels.

### Bài 9 — Leakage

Hai split có cùng một tài liệu hướng dẫn nhưng khác ID và khác vài dấu câu. Vì sao đây có thể là leakage? Nêu cách kiểm tra.

### Lời giải tự đối chiếu

**Bài 1.** Tổng ba vector là \([2,3]\), chia cho 3 được \([2/3,1]\). Hai vị trí padding không tham gia tổng hoặc mẫu số.

**Bài 2.** Norm của q là 1. Với \(d_1=[0; 0{,}6]\), cosine bằng 0; với \(d_2=[3,0]\), cosine bằng 1. Dot product lần lượt là 0 và 3 trong ví dụ này. Khi không normalize, norm của vector có thể làm dot product tăng dù hướng không gần hơn; cosine chỉ xét góc.

**Bài 3.** Positive là \(d_1\); negatives trong batch là \(d_2,d_3\). False negative có thể xảy ra nếu \(d_2\) cũng trả lời đúng hoặc liên quan hợp lệ với \(q_1\) nhưng chỉ được gán positive cho \(q_2\).

**Bài 4.** Cross-encoder phải xử lý 2 triệu cặp query-document mỗi truy vấn, quá tốn chi phí. Dùng bi-encoder và ANN để lấy candidate, có thể kết hợp BM25; sau đó cross-encoder chỉ rerank top vài chục candidate.

**Bài 5.** Recall@4 \(=3/5=0,6\). Precision@4 \(=3/4=0,75\). Reciprocal Rank \(=1/2=0,5\).

**Bài 6.** Chunk từng câu có thể tách điều kiện khỏi bước thực hiện và ngoại lệ, khiến đoạn được tìm thấy không đủ nghĩa để trả lời. Nên chunk theo section/heading hoặc gom các câu cùng ý, giữ tiêu đề và overlap vừa đủ ở ranh giới.

**Bài 7.** Dùng hybrid retrieval: giữ candidate BM25 có mã lỗi chính xác và candidate dense có nội dung ngữ nghĩa liên quan, hợp nhất theo RRF hoặc rank fusion rồi rerank. Kiểm tra exact identifier match như tín hiệu quan trọng.

**Bài 8.** ANN Recall@10 \(=8/10=0,8\). Nó đo mức ANN tái hiện top-10 theo exact vector similarity; task Recall@10 đo tỷ lệ tài liệu được gán relevant xuất hiện trong kết quả. Hai tập đích khác nhau.

**Bài 9.** Nội dung gần như giống nhau có thể xuất hiện ở train và test, giúp mô hình ghi nhớ hoặc retrieval tận dụng bản sao thay vì tổng quát hóa. Dùng exact hash sau chuẩn hóa, near-duplicate similarity và document-family/version mapping để phát hiện.

## 18. Checklist triển khai sentence embedding và semantic retrieval

- [ ] Đã xác định retrieval là symmetric similarity hay query-to-document bất đối xứng.
- [ ] Đã chọn checkpoint phù hợp ngôn ngữ, domain và objective.
- [ ] Đã giữ đúng tokenizer, pooling và prompt của model.
- [ ] Mean pooling có loại padding khỏi phép tính.
- [ ] Quy ước L2 normalization và similarity metric nhất quán ở encode/index/query.
- [ ] Đã xác minh positive pairs thực sự liên quan theo mục tiêu truy hồi.
- [ ] Đã kiểm tra false negatives trong in-batch/hard-negative mining.
- [ ] Train/validation/test không bị rò rỉ duplicate hoặc near-duplicate.
- [ ] Chunk giữ tiêu đề/ngữ cảnh và có kích thước phù hợp.
- [ ] Mỗi vector gắn với ID, metadata, quyền truy cập và source version.
- [ ] Query/document encoder và model version được đồng bộ với index.
- [ ] Đã đo exact retrieval trước khi tối ưu ANN.
- [ ] Đã đo ANN recall riêng với task retrieval recall.
- [ ] Đã báo Recall@k, Precision@k, MRR/nDCG và latency.
- [ ] Đã đánh giá theo ngôn ngữ, lớp truy vấn, tài liệu mới/cũ và nhóm khó.
- [ ] Đã cân nhắc BM25/hybrid cho mã, tên riêng và từ khóa chính xác.
- [ ] Đã đánh giá cross-encoder reranking cùng candidate recall và latency.
- [ ] Kết quả trả về có nguồn, chunk ID và metadata cần thiết.

**Ghi nhớ:** Sentence embedding nén một câu hoặc đoạn thành vector cố định; pooling phải phù hợp với cách model được huấn luyện và cần loại padding. Contrastive learning học đưa positive gần hơn negative, thường dùng InfoNCE, in-batch negatives và hard negatives; false negatives có thể làm hỏng tín hiệu học. Bi-encoder phù hợp lấy candidate ở corpus lớn vì document embeddings có thể được index trước; cross-encoder tương tác query-document sâu hơn và thường dùng rerank candidate. Dense retrieval tìm theo ngữ nghĩa, sparse retrieval mạnh với từ khóa chính xác, còn hybrid kết hợp ưu điểm của cả hai. Hãy đánh giá bằng Recall@k, Precision@k, MRR/nDCG trên corpus snapshot cố định, kiểm soát leakage và đo cả **chất lượng truy hồi, độ trễ, chi phí index và khả năng cập nhật**.
