# Đánh giá embedding bằng tác vụ downstream thay vì chỉ trực quan hóa

Embedding văn bản thường được biểu diễn bằng vector số thực để mã hóa ý nghĩa hoặc chức năng của từ, câu, đoạn văn hay tài liệu. Một biểu đồ t-SNE hoặc UMAP có thể cho thấy những điểm cùng chủ đề nằm gần nhau, nhưng hình ảnh đó **không đủ để kết luận embedding tốt**. Cách chiếu chiều thấp có thể bóp méo khoảng cách, tạo cụm trực quan hấp dẫn hoặc che giấu những khác biệt quan trọng đối với tác vụ thực tế.

Muốn biết embedding có hữu ích hay không, cần kiểm tra nó trong những **tác vụ downstream** mà hệ thống sẽ thực hiện: phân loại văn bản, tìm kiếm ngữ nghĩa, xếp hạng, đo độ tương đồng câu, gom cụm, phát hiện dữ liệu ngoài miền hoặc chuyển giao sang miền mới. Mỗi tác vụ đo một khía cạnh khác nhau của biểu diễn, vì vậy không có một metric duy nhất đại diện cho mọi trường hợp.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Bài thuộc chương **Biểu diễn văn bản**, tập trung vào cách đánh giá embedding bằng dữ liệu và tác vụ thật, cách xây giao thức so sánh công bằng, cũng như giới hạn của trực quan hóa.

Sau bài học, người học có thể:

- Phân biệt đánh giá intrinsic và extrinsic; giải thích vì sao downstream performance quan trọng với mục tiêu triển khai.
- Thiết kế frozen embedding + linear probe, k-NN, fine-tuning và retrieval evaluation.
- Chọn metric phù hợp cho classification, semantic similarity, ranking, clustering và retrieval.
- Tách dữ liệu để tránh leakage từ tài liệu trùng lặp, người dùng, chủ đề, thời gian hoặc nguồn.
- So sánh embedding model với baseline phù hợp và giữ cố định pipeline tiền xử lý.
- Hiểu vì sao t-SNE/UMAP không phải bằng chứng định lượng về chất lượng embedding.
- Kiểm tra robustness, domain shift, anisotropy, hubness, latency và chi phí triển khai.
- Báo cáo kết quả có thể tái lập, kèm độ bất định và phân tích lỗi.

## 1. Embedding là gì và “tốt” có nghĩa gì?

### 1.1. Vector biểu diễn văn bản

Một encoder nhận văn bản \(x\) và ánh xạ thành vector:

\[
f_\theta:x\longrightarrow\boldsymbol{z}\in\mathbb{R}^{d}.
\]

Với sentence embedding, \(x\) thường là câu hoặc đoạn ngắn; với document embedding, \(x\) có thể là toàn bộ tài liệu hoặc một chunk. Chiều vector \(d\), cách pooling, tokenizer, normalization và checkpoint đều ảnh hưởng đến kết quả.

Hai văn bản có nội dung gần nhau thường được kỳ vọng có vector gần nhau theo một độ đo như cosine similarity:

\[
\operatorname{cos}(\boldsymbol{z}_i,\boldsymbol{z}_j)
=\frac{\boldsymbol{z}_i^\top\boldsymbol{z}_j}
{\|\boldsymbol{z}_i\|_2\|\boldsymbol{z}_j\|_2}.
\]

Tuy nhiên, “gần nhau” chỉ có ý nghĩa khi phù hợp với định nghĩa liên quan của tác vụ. Hai câu cùng chủ đề nhưng trái nghĩa có thể cần phân biệt trong truy hồi câu trả lời; hai câu khác từ vựng nhưng diễn đạt cùng ý có thể cần được đặt gần nhau trong semantic search.

### 1.2. Chất lượng biểu diễn phụ thuộc tác vụ

Một embedding được xem là tốt khi giữ được thông tin cần thiết cho mục tiêu sử dụng, chẳng hạn:

- **Semantic search:** câu truy vấn tìm được tài liệu liên quan ở thứ hạng cao.
- **Classification:** vector hỗ trợ phân biệt nhãn với ít dữ liệu huấn luyện.
- **Semantic textual similarity (STS):** cosine similarity tương quan với mức độ tương đồng do con người đánh giá.
- **Clustering:** tài liệu cùng nhóm nội dung có thể được gom lại theo tiêu chí đã định nghĩa.
- **Transfer:** embedding vẫn hữu ích trên miền, thời gian hoặc ngôn ngữ chưa xuất hiện trong train.
- **Robustness:** biểu diễn không thay đổi quá mức vì lỗi chính tả, cách viết, định dạng hoặc nhiễu không làm đổi nghĩa.

Không nên gọi một embedding là “tốt nhất” nếu chưa nêu tác vụ, dữ liệu, ngôn ngữ, miền, ngân sách và metric.

### 1.3. Một mô hình có thể mạnh ở tác vụ này, yếu ở tác vụ khác

Ví dụ, model A có thể đạt Spearman cao trên bộ STS tổng quát nhưng retrieval Recall@10 thấp trên tài liệu kỹ thuật nội bộ. Model B có thể truy hồi tốt nhờ phân biệt truy vấn và tài liệu, nhưng không tạo ra cosine similarity tốt cho mọi cặp câu. Điều này không mâu thuẫn: objective huấn luyện và phân phối dữ liệu khác nhau.

Vì vậy, đánh giá cần bám vào **tác vụ triển khai**, đồng thời có một số bài kiểm tra bổ sung để hiểu giới hạn của biểu diễn.

## 2. Intrinsic và extrinsic evaluation

### 2.1. Intrinsic evaluation

Intrinsic evaluation đo tính chất của embedding trực tiếp hoặc trên benchmark được thiết kế riêng, ví dụ:

- Tương quan cosine với human similarity ratings.
- Neighborhood consistency hoặc nearest-neighbor purity.
- Cấu trúc hình học: norm distribution, anisotropy, hubness.
- Clustering metrics trên vector.
- Robustness của vector trước paraphrase/noise.

Các phép đo này hữu ích để chẩn đoán biểu diễn và so sánh một số thuộc tính, nhưng có thể không phản ánh mục tiêu cuối. Ví dụ, cosine similarity tương quan cao với đánh giá tương đồng chung không bảo đảm tài liệu chứa câu trả lời cần thiết sẽ đứng đầu danh sách retrieval.

### 2.2. Extrinsic evaluation

Extrinsic evaluation đưa embedding vào một tác vụ downstream và đo chất lượng đầu ra. Có thể chia thành:

1. **Frozen representation:** cố định encoder, huấn luyện classifier hoặc đánh giá similarity/retrieval trên vector.
2. **Fine-tuning:** cập nhật một phần hoặc toàn bộ encoder trên dữ liệu tác vụ.
3. **End-to-end system:** đánh giá toàn pipeline, bao gồm chunking, indexing, retrieval, reranking và ứng dụng cuối.

Frozen evaluation trả lời câu hỏi “embedding đã chứa thông tin hữu ích đến mức nào khi không thay đổi encoder?”. Fine-tuning trả lời “mô hình có thể thích nghi tới đâu với dữ liệu và ngân sách này?”. Hai câu hỏi bổ sung cho nhau, không thay thế nhau.

### 2.3. Khi nào dùng loại nào?

| Mục tiêu | Phép đánh giá nên ưu tiên |
| --- | --- |
| Chọn sentence embedding cho semantic search | Retrieval Recall@K, MRR, nDCG; sau đó kiểm tra end-to-end |
| Chọn embedding cho phân loại ít nhãn | Frozen linear probe, k-NN, macro-F1 |
| Đo semantic similarity | Spearman/Pearson trên human ratings |
| Kiểm tra cấu trúc chủ đề | Clustering metrics + audit cụm |
| Đánh giá chuyển giao miền | Group/time/domain holdout |
| Đánh giá model đã fine-tune | Validation/test của tác vụ thật, cùng ngân sách |

Nếu sản phẩm cuối là search, không nên chọn model chỉ vì biểu đồ t-SNE đẹp hoặc STS score cao. Nếu sản phẩm là phân loại, retrieval metric cũng không đủ để quyết định.

## 3. Thiết kế giao thức so sánh công bằng

### 3.1. Xác định đơn vị dữ liệu và nhãn

Trước khi tính embedding, xác định rõ:

- Đơn vị mẫu: token, câu, đoạn, chunk hay tài liệu.
- Nhãn mục tiêu: chủ đề, ý định, relevance, similarity, duplicate hay nhóm khác.
- Một truy vấn có thể có nhiều positive documents hay chỉ một nhãn đúng.
- Cách xử lý tài liệu dài hơn giới hạn tokenizer.
- Văn bản đa ngôn ngữ, code-switching, emoji, bảng và định dạng đặc biệt có xuất hiện không.

Nếu model A nhận một câu, model B nhận cả đoạn, kết quả không còn chỉ phản ánh chất lượng embedding. Phải chuẩn hóa input protocol hoặc ghi rõ đó là so sánh toàn pipeline.

### 3.2. Tách train/validation/test theo nguy cơ leakage

Chia ngẫu nhiên từng dòng không phải lúc nào cũng an toàn. Nếu nhiều mẫu đến từ cùng tài liệu, người dùng, hội thoại, khách hàng, tác giả hoặc thời điểm, các bản gần trùng có thể xuất hiện ở cả train và test.

Hãy chọn split theo mục tiêu tổng quát hóa:

- **Random stratified split:** phù hợp khi mẫu độc lập và muốn giữ phân phối nhãn.
- **Group split:** giữ toàn bộ mẫu cùng user/document/source/customer trong một split.
- **Time split:** train trên dữ liệu quá khứ, test trên tương lai.
- **Domain/source split:** test trên nguồn hoặc miền chưa thấy.
- **Language split:** kiểm tra chuyển giao sang ngôn ngữ chưa được dùng trong huấn luyện, nếu mục tiêu cần điều đó.

Không được fit classifier, scaler, PCA, threshold, normalization statistics hoặc hyperparameter trên test. Encoder pretrained bên ngoài có thể đã học từ corpus không công khai; cần ghi rõ nguy cơ benchmark contamination nếu có thông tin.

### 3.3. Deduplication và near-duplicate control

Các cặp gần trùng có thể làm retrieval/classification score cao giả tạo. Nên kiểm tra:

- Exact duplicate sau chuẩn hóa.
- Near duplicate theo n-gram/MinHash hoặc similarity.
- Các phiên bản tài liệu khác nhau theo thời gian.
- Cùng một câu hỏi được paraphrase giữa các split.

Nếu task thực tế cần truy hồi phiên bản mới của tài liệu cũ, không nhất thiết phải loại tất cả near-duplicate; cần chọn split phản ánh đúng kịch bản triển khai và mô tả quy tắc.

### 3.4. Cố định preprocessing và pooling

Các yếu tố phải giữ nhất quán:

- Tokenizer và phiên bản.
- Truncation/max sequence length.
- Chunking/overlap nếu dùng document chunks.
- Pooling: CLS, mean pooling có mask, max pooling hoặc pooling chuyên biệt.
- L2 normalization có/không.
- Precision và batch size inference.

Mean pooling cần loại padding tokens khỏi trung bình. Nếu không, vector câu dài/ngắn có thể bị ảnh hưởng bởi tỷ lệ padding. Với model có sentence embedding head riêng, nên dùng đúng API/pooling mà model công bố.

### 3.5. Baseline và ngân sách

Nên so sánh embedding model với baseline phù hợp:

- TF-IDF + linear classifier cho text classification.
- BM25 cho lexical retrieval.
- Random/frequency baseline nếu cần kiểm tra sanity.
- Pretrained encoder phổ thông và sentence embedding model chuyên dụng.
- Frozen linear probe và fine-tuned encoder.

Ghi số tham số, chiều embedding, token limit, batch size, hardware, latency, throughput và memory. Một model chính xác hơn một chút nhưng chậm hoặc tốn tài nguyên hơn nhiều có thể không phù hợp sản phẩm.

### 3.6. Dùng validation để lựa chọn

Chọn learning rate, regularization, classifier, pooling, normalization, threshold, top-K hoặc reranking trên validation. Khi đã chốt pipeline, đánh giá test một lần theo protocol. Nếu thử nhiều model/config trên test rồi chọn kết quả cao nhất, test đã trở thành validation và metric cuối bị lạc quan.

### 3.7. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A["Xác định tác vụ và đơn vị mẫu"] --> B["Kiểm tra nhãn, deduplicate và group"]
    B --> C["Chia train / validation / test"]
    C --> D["Tính embedding theo cùng preprocessing"]
    D --> E["Train probe hoặc chạy downstream task"]
    E --> F["Chọn cấu hình bằng validation"]
    F --> G["Đóng băng pipeline"]
    G --> H["Đánh giá test độc lập"]
    H --> I["Phân tích lỗi, độ bất định và chi phí"]
~~~

## 4. Frozen embedding và linear probe

### 4.1. Linear probe đo điều gì?

Linear probe cố định encoder \(f_\theta\), tạo embedding \(\boldsymbol{z}_i\), rồi học một classifier tuyến tính:

\[
\hat y_i=\operatorname{softmax}(W\boldsymbol{z}_i+\boldsymbol b).
\]

Vì encoder không được cập nhật, kết quả phản ánh mức độ thông tin cần cho nhãn đã **sẵn có và có thể tách tuyến tính** trong embedding. Linear probe tốt không chứng minh mọi thông tin đều được giữ; probe kém cũng có thể do tác vụ cần decision boundary phi tuyến hoặc nhãn không phù hợp.

### 4.2. Ưu điểm và giới hạn

Ưu điểm:

- Ít tham số cần huấn luyện, dễ so sánh nhiều encoder.
- Hạn chế khác biệt do fine-tuning và optimizer.
- Hữu ích khi downstream chỉ có ít nhãn.
- Có thể kiểm tra transferability của biểu diễn.

Giới hạn:

- Phụ thuộc regularization, chuẩn hóa và số lượng nhãn.
- Không tận dụng khả năng thích nghi của encoder.
- Một encoder có thể tốt cho k-NN nhưng linear probe chưa tốt, hoặc ngược lại.
- Nếu vector có anisotropy/scale bất thường, classifier có thể bị ảnh hưởng.

### 4.3. Chuẩn bị embedding không leakage

Giả sử đã có ma trận:

- `X_train`: shape \([N_{\mathrm{train}},d]\).
- `X_val`: shape \([N_{\mathrm{val}},d]\).
- `X_test`: shape \([N_{\mathrm{test}},d]\).
- `y_train`, `y_val`, `y_test`: nhãn tương ứng.

Encoder phải ở eval mode và không cập nhật gradient khi trích xuất frozen embeddings. Nếu embedding được normalize hoặc giảm chiều, mọi tham số học được từ dữ liệu chỉ fit trên train hoặc train-validation theo giao thức đã chọn.

### 4.4. Ví dụ linear probe bằng scikit-learn

~~~python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report,
)

# X_train, X_val, X_test là embedding đã trích xuất.
# y_* là nhãn tương ứng; không đưa test vào bước fit.
probe = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
        random_state=17,
    ),
)
probe.fit(X_train, y_train)

val_pred = probe.predict(X_val)
print("Validation accuracy:", accuracy_score(y_val, val_pred))
print(
    "Validation macro-F1:",
    f1_score(y_val, val_pred, average="macro"),
)

# Sau khi chốt cấu hình dựa trên validation:
test_pred = probe.predict(X_test)
print("Test accuracy:", accuracy_score(y_test, test_pred))
print(
    classification_report(
        y_test, test_pred, zero_division=0
    )
)
~~~

`StandardScaler` được fit bên trong pipeline, do đó chỉ học mean/scale từ dữ liệu truyền vào `fit` (ở đây là train). `class_weight="balanced"` có thể hữu ích khi nhãn mất cân bằng, nhưng nên so sánh với không reweight và báo per-class metrics. Với embedding đã L2-normalized, StandardScaler có thể làm thay đổi hình học cosine; nên coi normalization là một biến thể cần kiểm tra, không áp dụng máy móc.

### 4.5. Chọn regularization và classifier

Logistic regression có hệ số regularization \(C\). \(C\) lớn nghĩa là regularization yếu hơn; \(C\) nhỏ regularization mạnh hơn. Chọn \(C\) bằng validation hoặc cross-validation chỉ trên train. Nếu dữ liệu rất ít, nested cross-validation có thể giảm bias trong lựa chọn hyperparameter.

Có thể so sánh:

- Logistic regression.
- Linear SVM.
- Ridge classifier.
- k-NN.

Nhưng không nên thử hàng chục classifier rồi chỉ báo kết quả cao nhất mà không nêu search space và ngân sách. Mục tiêu linear probe là đánh giá biểu diễn với probe đơn giản và có kiểm soát.

### 4.6. Probe capacity

Linear probe và MLP probe đo những khả năng khác nhau. Một MLP nhiều tầng có thể học boundary phi tuyến và bù một phần hạn chế của embedding; nếu MLP rất mạnh, kết quả không còn phản ánh trực tiếp khả năng tách tuyến tính. Khi báo cáo, ghi:

- Số tầng, hidden dimension, activation.
- Số tham số probe.
- Optimizer, learning rate, epochs và early stopping.
- Có cập nhật encoder hay không.

Nên báo frozen linear probe như phép đo cơ bản, sau đó thêm probe phi tuyến nếu có lý do.

## 5. k-NN và neighborhood evaluation

### 5.1. Ý tưởng

k-nearest neighbors (k-NN) dự đoán nhãn một mẫu bằng nhãn của \(k\) vector gần nhất trong tập tham chiếu. Với cosine similarity, vector thường được L2-normalize trước khi tính tích vô hướng:

\[
\operatorname{sim}(\boldsymbol z_i,\boldsymbol z_j)
=\boldsymbol z_i^\top\boldsymbol z_j
\quad\text{khi}\quad
\|\boldsymbol z_i\|_2=\|\boldsymbol z_j\|_2=1.
\]

k-NN kiểm tra xem các mẫu cùng nhãn có nằm trong neighborhood gần nhau hay không mà không cần huấn luyện classifier phức tạp. Nó phù hợp để đánh giá few-shot hoặc label efficiency, nhưng phụ thuộc mạnh vào \(k\), distance metric, class imbalance và mật độ dữ liệu.

### 5.2. Weighted k-NN

Thay vì bỏ phiếu đều, có thể gán trọng số theo similarity:

\[
\operatorname{score}(c\mid x)
=\sum_{j\in\mathcal N_k(x)}
\mathbb{1}[y_j=c]\exp(\operatorname{sim}(z_x,z_j)/\tau),
\]

với \(\tau\) là temperature. Temperature nhỏ làm các neighbor gần nhất chi phối mạnh hơn.

### 5.3. Ví dụ cosine k-NN

~~~python
from sklearn.preprocessing import normalize
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import f1_score, accuracy_score

# L2-normalize embedding; fit normalization không cần học từ test.
Xtr = normalize(X_train, norm="l2")
Xv = normalize(X_val, norm="l2")
Xt = normalize(X_test, norm="l2")

knn = KNeighborsClassifier(
    n_neighbors=5,
    metric="cosine",
    weights="distance",
)
knn.fit(Xtr, y_train)
val_pred = knn.predict(Xv)
print("k-NN validation accuracy:", accuracy_score(y_val, val_pred))
print(
    "k-NN validation macro-F1:",
    f1_score(y_val, val_pred, average="macro"),
)

# Chỉ đánh giá test sau khi đã chọn k/metric trên validation.
test_pred = knn.predict(Xt)
print("k-NN test macro-F1:", f1_score(y_test, test_pred, average="macro"))
~~~

`metric="cosine"` đo cosine distance trong scikit-learn; nếu dùng vector đã normalize, kết quả gần tương đương inner product ranking. Với dataset lớn, k-NN brute force có thể chậm; dùng approximate nearest neighbor (ANN) cần đo recall của index so với exact search.

### 5.4. Neighborhood purity và label consistency

Neighborhood purity có thể tính tỷ lệ \(k\) nearest neighbors cùng nhãn với query:

\[
\operatorname{Purity@k}
=\frac{1}{N}\sum_{i=1}^{N}
\frac{1}{k}\sum_{j\in\mathcal N_k(i)}
\mathbb{1}[y_j=y_i].
\]

Khi tính trên cùng tập đã dùng làm neighbors, cần loại chính query khỏi danh sách; nếu không, self-match làm metric cao giả tạo. Tốt hơn là dùng held-out queries và train/reference embeddings, hoặc leave-one-out đúng cách.

Purity phụ thuộc phân phối lớp: lớp phổ biến có thể chiếm phần lớn neighborhood. Nên báo purity theo lớp, macro average và confusion giữa các lớp.

### 5.5. Hubness

Trong không gian chiều cao, một số vector có thể xuất hiện như neighbor của rất nhiều query; chúng được gọi là **hubs**. Hubness làm neighborhood retrieval thiên về một số tài liệu phổ biến, ngay cả khi chúng không liên quan trực tiếp.

Có thể đo số lần mỗi vector được chọn làm neighbor (k-occurrence count), xem histogram và các hubs cực đoan. Kiểm tra hubness cùng vector norm, anisotropy và phân phối cosine similarity. Các phép hiệu chỉnh như CSLS hoặc centering có thể giúp trong một số bài toán, nhưng cần đánh giá trên validation và không mặc định phù hợp mọi retrieval task.

## 6. Đánh giá semantic search và retrieval

### 6.1. Tập truy vấn và tập tài liệu

Retrieval evaluation có hai tập:

- **Queries:** câu hỏi hoặc nhu cầu tìm kiếm.
- **Corpus:** tài liệu/chunk có thể được truy hồi.

Mỗi query có một hoặc nhiều positive documents, được lưu bằng qrels (query relevance judgments). Relevance có thể nhị phân (relevant/not relevant) hoặc graded (ví dụ 0–3 mức liên quan).

Phải xác định đúng đơn vị retrieval: tài liệu, đoạn, chunk hay câu. Nếu hệ thống thực tế truy hồi chunk, benchmark nên đánh giá chunk retrieval hoặc có bước aggregate chunks về document. Đếm một tài liệu có 20 chunks như 20 ground-truth positives có thể làm metric thiên lệch nếu không định nghĩa rõ.

### 6.2. Recall@K

Với query \(q\), tập relevant documents \(R_q\) và top-K retrieved documents \(A_q^K\):

\[
\operatorname{Recall@K}(q)
=\frac{|A_q^K\cap R_q|}{|R_q|}.
\]

Recall@K đo tỷ lệ tài liệu liên quan được tìm thấy trong top K. Nó hữu ích khi muốn bảo đảm hệ thống không bỏ sót evidence, nhưng không phản ánh thứ tự bên trong top-K. Với query có nhiều positives, Recall@K thường khác đáng kể so với HitRate@K.

### 6.3. Precision@K và HitRate@K

\[
\operatorname{Precision@K}(q)
=\frac{|A_q^K\cap R_q|}{K}.
\]

HitRate@K bằng 1 nếu có ít nhất một relevant document trong top-K, ngược lại bằng 0. Precision@K hữu ích khi số kết quả hiển thị cố định; HitRate@K phù hợp khi chỉ cần biết truy vấn có tìm được ít nhất một kết quả tốt hay không.

Nếu query có ít hơn K documents trong corpus, cần quy định denominator là K hay số kết quả thực trả về.

### 6.4. Mean Reciprocal Rank (MRR)

MRR đo vị trí của relevant result đầu tiên:

\[
\operatorname{RR}(q)=
\begin{cases}
\frac{1}{r_q}, & \text{nếu có relevant result ở rank }r_q,\\
0, & \text{nếu không có trong danh sách đánh giá.}
\end{cases}
\]

\[
\operatorname{MRR}=\frac{1}{|Q|}
\sum_{q\in Q}\operatorname{RR}(q).
\]

MRR phù hợp khi người dùng chủ yếu cần một kết quả đúng đầu tiên. Nó bỏ qua chất lượng các kết quả relevant tiếp theo.

### 6.5. nDCG@K

Với relevance grade \(rel_i\) ở vị trí \(i\), Discounted Cumulative Gain:

\[
\operatorname{DCG@K}
=\sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)}.
\]

nDCG chuẩn hóa DCG bằng giá trị lý tưởng IDCG:

\[
\operatorname{nDCG@K}
=\frac{\operatorname{DCG@K}}{\operatorname{IDCG@K}}.
\]

nDCG@K đánh giá cả thứ tự và mức độ liên quan, phù hợp khi relevance có nhiều cấp. Cần quy định grade, cách tính IDCG và query không có relevant judgments.

### 6.6. Ví dụ tính retrieval metrics

Giả sử query có relevant docs \(\{A,C,E\}\), hệ thống trả top-5 \([B,A,D,C,F]\).

- Recall@5 \(=2/3\), vì tìm được A và C.
- Precision@5 \(=2/5\).
- HitRate@5 \(=1\).
- RR \(=1/2\), vì relevant đầu tiên ở vị trí 2.
- nDCG@5 cần relevance grades; với binary relevance, DCG chỉ cộng các vị trí có relevant.

Ví dụ cho thấy Recall@K không cho biết relevant result đầu tiên ở vị trí nào, còn MRR không đo được tổng số positives tìm thấy.

### 6.7. Cosine retrieval bằng exact search

~~~python
import numpy as np
from sklearn.preprocessing import normalize

# query_embeddings: [Nq, D]
# document_embeddings: [Nd, D]
# qrels: dict {query_index: set(document_index)}
Q = normalize(query_embeddings, norm="l2")
D = normalize(document_embeddings, norm="l2")
similarity = Q @ D.T


def recall_at_k(similarity, qrels, k):
    recalls = []
    for query_id, relevant in qrels.items():
        if not relevant:
            continue
        top_ids = np.argsort(-similarity[query_id])[:k]
        found = len(set(top_ids.tolist()) & set(relevant))
        recalls.append(found / len(relevant))
    return float(np.mean(recalls)) if recalls else float("nan")


def mrr_at_k(similarity, qrels, k):
    reciprocal_ranks = []
    for query_id, relevant in qrels.items():
        if not relevant:
            continue
        top_ids = np.argsort(-similarity[query_id])[:k]
        rank = next(
            (rank for rank, doc_id in enumerate(top_ids, start=1)
             if int(doc_id) in relevant),
            None,
        )
        reciprocal_ranks.append(0.0 if rank is None else 1.0 / rank)
    return float(np.mean(reciprocal_ranks)) if reciprocal_ranks else float("nan")


print("Recall@10:", recall_at_k(similarity, qrels, k=10))
print("MRR@10:", mrr_at_k(similarity, qrels, k=10))
~~~

Đây là exact cosine search, tạo ma trận similarity kích thước \(N_q\times N_d\); memory tăng theo tích số query và documents. Với corpus lớn, cần dùng block-wise matrix multiplication hoặc ANN index. Đo retrieval metric của ANN index riêng để biết approximation làm mất bao nhiêu recall so với exact search.

### 6.8. Bi-encoder và cross-encoder

Bi-encoder mã hóa query và document độc lập, rồi so vector bằng dot product/cosine. Nó thuận tiện cho indexing và tìm kiếm trên corpus lớn. Cross-encoder nhận cặp query-document cùng lúc và dự đoán relevance, thường có khả năng xếp hạng chính xác hơn nhưng phải chạy model cho từng cặp.

Một pipeline thường gặp:

1. Bi-encoder truy hồi top-N candidates.
2. Cross-encoder rerank top-N.
3. Đánh giá retrieval trước rerank và sau rerank.

Không quy toàn bộ cải thiện reranking cho embedding bi-encoder. Cần báo riêng Recall@N của retriever và nDCG/MRR sau reranker.

### 6.9. Retrieval theo ngôn ngữ và miền

Với corpus đa ngôn ngữ, báo metric theo ngôn ngữ query và ngôn ngữ document: same-language, cross-language và code-switching. Với dữ liệu theo domain, báo theo nguồn/nhóm sản phẩm/thời gian. Macro average theo query group có thể giúp tránh domain lớn che lấp domain nhỏ.

## 7. Semantic textual similarity và paraphrase

### 7.1. Human similarity ratings

Trong STS, mỗi cặp câu \((s_i,t_i)\) có điểm tương đồng do người đánh giá gán. Model tạo cosine score:

\[
\hat s_i=\operatorname{cos}(f(s_i),f(t_i)).
\]

Ta so thứ tự hoặc giá trị score với human ratings. Nếu ratings chủ yếu là thứ bậc, rank correlation thường phù hợp; nếu khoảng cách số có ý nghĩa tuyến tính, Pearson correlation có thể bổ sung.

### 7.2. Spearman và Pearson

Pearson correlation đo tương quan tuyến tính:

\[
r=\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sqrt{\sum_i(x_i-\bar x)^2\sum_i(y_i-\bar y)^2}}.
\]

Spearman correlation là Pearson correlation trên rank của hai biến. Spearman cao cho biết thứ tự similarity được bảo toàn tốt, dù score chưa calibration về cùng thang với human ratings.

Nếu cần dùng cosine như confidence score trong hệ thống, ngoài correlation còn phải kiểm tra calibration hoặc chọn threshold trên validation.

### 7.3. Ví dụ STS

~~~python
from scipy.stats import pearsonr, spearmanr
from sklearn.metrics import mean_squared_error
import numpy as np
from sklearn.preprocessing import normalize

# sentence_a_embeddings, sentence_b_embeddings: [N, D]
# human_scores: [N], cùng thứ tự cặp câu.
A = normalize(sentence_a_embeddings, norm="l2")
B = normalize(sentence_b_embeddings, norm="l2")
predicted_scores = np.sum(A * B, axis=1)

pearson = pearsonr(predicted_scores, human_scores).statistic
spearman = spearmanr(predicted_scores, human_scores).statistic
mse = mean_squared_error(human_scores, predicted_scores)
print("Pearson:", pearson)
print("Spearman:", spearman)
print("MSE:", mse)
~~~

MSE chỉ có ý nghĩa nếu thang cosine và thang human ratings được ánh xạ tương thích; nếu human scores nằm trong 0–5 còn cosine nằm trong -1–1, MSE thô có thể không phù hợp. Có thể fit phép calibration trên validation, nhưng không fit trên test.

### 7.4. Paraphrase identification

Paraphrase identification là phân loại cặp câu có cùng ý nghĩa hay không. Có thể dùng cosine similarity và threshold, hoặc concatenate hai embedding rồi train classifier. Metric gồm accuracy, precision, recall, F1, ROC-AUC hoặc PR-AUC tùy imbalance và chi phí false positive/false negative.

Một benchmark paraphrase không giống STS: nhãn nhị phân có thể coi hai câu “gần chủ đề nhưng không tương đương” là negative. Vì vậy embedding tốt cho topical similarity có thể không tốt cho paraphrase detection.

### 7.5. Hard negatives

Hard negatives là cặp văn bản rất giống về từ vựng/chủ đề nhưng không liên quan theo nhãn tác vụ. Chúng kiểm tra embedding có nắm quan hệ cần thiết hay chỉ khớp từ khóa. Ví dụ:

- “Cách hủy đơn hàng” và “Cách hoàn tiền đơn hàng”.
- “Thuốc A có tương tác với B không?” và “Thuốc B có tương tác với A không?”.
- Hai tài liệu cùng nhắc tên sản phẩm nhưng nói về tính năng khác nhau.

Hard negatives cần được gán nhãn chính xác. Nếu một cặp thực ra có liên quan nhưng bị đánh dấu negative, metric và training signal sẽ sai.

## 8. Đánh giá text classification

### 8.1. Accuracy không đủ khi nhãn mất cân bằng

Accuracy:

\[
\operatorname{Accuracy}
=\frac{\text{số dự đoán đúng}}{\text{tổng số mẫu}}.
\]

Nếu 95% dữ liệu thuộc lớp A, classifier luôn dự đoán A có accuracy 95% nhưng không phát hiện lớp B. Cần xem confusion matrix, per-class precision/recall/F1 và macro-F1.

### 8.2. Precision, recall và F1

Với một lớp được xem là positive:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN},
\]

\[
F1=2\frac{\operatorname{Precision}\cdot\operatorname{Recall}}
{\operatorname{Precision}+\operatorname{Recall}}.
\]

- Precision quan trọng khi false positives tốn chi phí.
- Recall quan trọng khi bỏ sót lớp gây hậu quả.
- F1 cân bằng precision và recall theo harmonic mean.

Macro-F1 tính F1 từng lớp rồi trung bình đều, giúp lớp hiếm có tiếng nói. Weighted-F1 trung bình theo support nên phản ánh phân phối mẫu hơn nhưng có thể bị lớp phổ biến chi phối. Micro-F1 cộng TP/FP/FN trước khi tính; trong single-label multiclass, micro-F1 bằng accuracy.

### 8.3. ROC-AUC và PR-AUC

ROC-AUC đo khả năng xếp hạng positive cao hơn negative qua các threshold; PR-AUC tập trung vào precision-recall và thường hữu ích hơn khi positive rất hiếm. Cần ghi cách tính multiclass (one-vs-rest, macro, weighted) và cách xử lý lớp thiếu trong split.

Nếu sản phẩm cần quyết định ở một threshold cụ thể, AUC không đủ. Chọn threshold bằng validation theo mục tiêu precision/recall, sau đó đóng băng trước test.

### 8.4. Linear probe so với fine-tuning

Để so sánh công bằng:

| Thiết lập | Encoder | Classifier/head | Ý nghĩa |
| --- | --- | --- | --- |
| Frozen linear probe | Cố định | Linear | Thông tin sẵn có và tách tuyến tính |
| Frozen MLP probe | Cố định | Phi tuyến | Thông tin có thể khai thác bằng head mạnh hơn |
| Partial fine-tuning | Một số layer được cập nhật | Task head | Khả năng thích nghi một phần |
| Full fine-tuning | Toàn encoder được cập nhật | Task head | Hiệu quả khi có dữ liệu/compute cho adaptation |

Full fine-tuning có thể đạt điểm cao hơn nhưng cần nhiều nhãn, compute và kiểm soát overfitting. Không thể dùng kết quả fine-tuned để kết luận embedding gốc đã tốt hơn nếu encoder đã thay đổi mạnh.

### 8.5. Few-shot và label efficiency

Đánh giá với 1, 5, 10, 20 hoặc 100 examples mỗi lớp có thể cho biết embedding cần bao nhiêu nhãn để đạt mức chất lượng. Nên lặp nhiều lần lấy mẫu support set và báo mean/std. Chọn support set theo stratification/group phù hợp; không để cùng tài liệu hoặc cùng người dùng xuất hiện cả support và query nếu mục tiêu cần generalize sang nhóm mới.

## 9. Clustering và đánh giá cấu trúc nhóm

### 9.1. Clustering không đồng nghĩa classification

Clustering tìm cấu trúc nhóm mà không dùng nhãn trong bước fit. Nếu sau đó dùng ground-truth labels để đo chất lượng, cần phân biệt:

- **Unsupervised clustering:** thuật toán chỉ nhận embedding.
- **External evaluation:** nhãn tham chiếu chỉ dùng để tính metric sau khi cluster.
- **Model selection:** nếu chọn số cụm/hyperparameter dựa trên labels, đánh giá đó không còn hoàn toàn unsupervised.

### 9.2. Silhouette score

Với mẫu \(i\), \(a(i)\) là khoảng cách trung bình tới các mẫu cùng cluster, \(b(i)\) là khoảng cách trung bình nhỏ nhất tới một cluster khác:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}.
\]

Silhouette nằm trong khoảng \([-1,1]\); cao thường biểu thị cluster tách biệt và compact theo distance đã chọn. Metric có thể thiên về cluster lồi/compact và không phù hợp mọi hình dạng hoặc mật độ. Cần chọn metric distance phù hợp (cosine/euclidean) và ghi cách tính.

### 9.3. Adjusted Rand Index (ARI)

ARI so sánh cặp mẫu có cùng/khác cluster giữa dự đoán và nhãn tham chiếu, có điều chỉnh theo mức đồng thuận ngẫu nhiên. ARI bằng 1 khi phân hoạch trùng khớp, gần 0 ở mức ngẫu nhiên theo kỳ vọng, và có thể âm khi tệ hơn kỳ vọng ngẫu nhiên.

ARI không phụ thuộc tên cluster: nhãn cluster 0 và 1 có thể hoán đổi mà metric không đổi.

### 9.4. Normalized Mutual Information (NMI)

NMI đo lượng thông tin chung giữa cluster assignment \(C\) và nhãn \(Y\), chuẩn hóa theo entropy của hai biến. Có nhiều quy ước normalization (arithmetic/geometric mean); phải ghi rõ implementation.

NMI và ARI không đo cùng một điều. NMI có thể ít nhạy với một số kiểu over/under-clustering khác ARI; nên báo cả hai nếu cluster quality quan trọng.

### 9.5. Ví dụ clustering

~~~python
from sklearn.cluster import KMeans
from sklearn.metrics import (
    adjusted_rand_score,
    normalized_mutual_info_score,
    silhouette_score,
)
from sklearn.preprocessing import normalize

X = normalize(X_documents, norm="l2")
cluster_ids = KMeans(
    n_clusters=num_clusters,
    n_init=20,
    random_state=23,
).fit_predict(X)

# y_reference chỉ dùng sau fit để đánh giá external metrics.
ari = adjusted_rand_score(y_reference, cluster_ids)
nmi = normalized_mutual_info_score(y_reference, cluster_ids)
silhouette = silhouette_score(X, cluster_ids, metric="euclidean")
print("ARI:", ari, "NMI:", nmi, "Silhouette:", silhouette)
~~~

Nếu `num_clusters` được lấy từ số lớp ground truth, việc dùng nhãn đó để định số cụm là một lựa chọn có giám sát trong model selection. Hãy ghi rõ. Với dataset lớn, silhouette trên toàn bộ cặp khoảng cách có thể tốn kém; có thể lấy mẫu có seed hoặc dùng phương pháp xấp xỉ, nhưng phải mô tả.

### 9.6. Cụm có thể không khớp taxonomy

Nhãn chủ đề do con người gán có thể là đa nhãn, phân cấp hoặc không loại trừ nhau. KMeans tạo phân hoạch cứng, mỗi mẫu thuộc một cụm. Nếu dữ liệu có nhiều chủ đề, có thể cần soft clustering, hierarchical clustering hoặc multilabel evaluation thay vì buộc mọi embedding vào một cluster duy nhất.

Clustering tốt theo nhãn chủ đề không đồng nghĩa retrieval tốt: hai tài liệu cùng chủ đề có thể không trả lời cùng một câu hỏi.

## 10. Trực quan hóa embedding: dùng đúng vai trò

### 10.1. PCA

Principal Component Analysis (PCA) tìm các hướng tuyến tính giữ nhiều phương sai nhất. PCA hữu ích để xem cấu trúc tuyến tính, phương sai theo chiều và nén vector trước một số downstream tasks.

PCA 2D chỉ giữ hai hướng có phương sai lớn nhất; thông tin liên quan tới nhãn nhưng phương sai nhỏ có thể bị bỏ. Nếu fit PCA trên toàn bộ train+test rồi dùng hình để chọn model, test đã tham gia model selection. Khi chỉ trực quan hóa exploratory, có thể fit trên một tập mô tả riêng và ghi rõ phạm vi.

### 10.2. t-SNE

t-SNE cố gắng bảo toàn neighborhood xác suất ở không gian thấp. Nó hữu ích để xem local neighborhoods, nhưng:

- Khoảng cách giữa các cụm xa nhau không phản ánh đáng tin cậy khoảng cách toàn cục.
- Kích thước cụm và khoảng trống giữa cụm có thể bị biến dạng.
- Kết quả phụ thuộc perplexity, initialization, learning rate và seed.
- Có thể tạo các cụm tách rời ngay cả khi cấu trúc gốc không có ranh giới rõ.

Không so sánh trực tiếp khoảng cách/diện tích cụm giữa các biểu đồ t-SNE với hyperparameter khác nhau.

### 10.3. UMAP

UMAP xây dựng graph neighborhood và tối ưu biểu diễn chiều thấp để giữ cấu trúc lân cận. Kết quả phụ thuộc `n_neighbors`, `min_dist`, metric, seed và sampling. UMAP thường giữ một phần cấu trúc toàn cục tốt hơn t-SNE trong một số tình huống, nhưng không có bảo đảm rằng mọi khoảng cách 2D tương ứng với cosine distance gốc.

### 10.4. Không suy luận chất lượng từ biểu đồ 2D

Một biểu đồ đẹp có thể chỉ phản ánh:

- Lớp có từ vựng riêng biệt, không phải semantic structure sâu.
- Phân phối dữ liệu/sampling trong tập được vẽ.
- Hyperparameter của thuật toán projection.
- Một số outliers bị bỏ khỏi hình.

Nên kết hợp visualization với downstream metric, nearest-neighbor examples, confusion/error analysis và kiểm tra trên split độc lập.

### 10.5. Ví dụ PCA và UMAP

~~~python
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA
from sklearn.preprocessing import normalize

# Chỉ lấy mẫu để vẽ; không dùng hình này làm metric model selection.
X_vis = normalize(X_documents, norm="l2")
labels_vis = labels_documents

pca_2d = PCA(n_components=2, random_state=11)
coords = pca_2d.fit_transform(X_vis)
plt.figure(figsize=(8, 6))
plt.scatter(coords[:, 0], coords[:, 1], c=labels_vis, s=8, alpha=0.6)
plt.title("PCA projection (exploratory)")
plt.xlabel("PC 1")
plt.ylabel("PC 2")
plt.show()

# UMAP là thư viện tùy chọn: pip install umap-learn
import umap

umap_coords = umap.UMAP(
    n_neighbors=15,
    min_dist=0.1,
    metric="cosine",
    random_state=11,
).fit_transform(X_vis)
plt.figure(figsize=(8, 6))
plt.scatter(
    umap_coords[:, 0], umap_coords[:, 1],
    c=labels_vis, s=8, alpha=0.6,
)
plt.title("UMAP projection (exploratory)")
plt.show()
~~~

Nếu nhiều nhãn hoặc nhãn nhạy cảm, cần cân nhắc quyền riêng tư trước khi vẽ hoặc chia sẻ embedding. Điểm embedding có thể chứa thông tin về người viết, chủ đề hoặc dữ liệu huấn luyện; không mặc định vector là dữ liệu vô danh.

## 11. Trích xuất embedding đúng cách

### 11.1. Pooling từ token embeddings

Transformer thường trả hidden states theo token, shape \([B,L,D]\). Để có sentence embedding, một cách đơn giản là masked mean pooling:

\[
\boldsymbol z_b=
\frac{\sum_{\ell=1}^{L}m_{b,\ell}\boldsymbol h_{b,\ell}}
{\sum_{\ell=1}^{L}m_{b,\ell}+\epsilon},
\]

trong đó \(m_{b,\ell}\) là attention mask, bằng 1 cho token hợp lệ và 0 cho padding. Pooling này không tự đảm bảo chất lượng sentence embedding; một số model cần CLS pooling hoặc pooling head riêng đã được huấn luyện.

### 11.2. Ví dụ trích xuất bằng Hugging Face Transformers

~~~python
import torch
import torch.nn.functional as F


@torch.inference_mode()
def encode_texts(texts, tokenizer, model, device, max_length=256):
    model.eval()
    batches = []
    batch_size = 32

    for start in range(0, len(texts), batch_size):
        batch_texts = texts[start:start + batch_size]
        encoded = tokenizer(
            batch_texts,
            padding=True,
            truncation=True,
            max_length=max_length,
            return_tensors="pt",
        )
        encoded = {
            key: value.to(device)
            for key, value in encoded.items()
        }
        outputs = model(**encoded)
        token_embeddings = outputs.last_hidden_state
        attention_mask = encoded["attention_mask"]
        mask = attention_mask.unsqueeze(-1).to(
            dtype=token_embeddings.dtype
        )

        summed = (token_embeddings * mask).sum(dim=1)
        counts = mask.sum(dim=1).clamp_min(1.0)
        sentence_embeddings = summed / counts
        sentence_embeddings = F.normalize(
            sentence_embeddings.float(), p=2, dim=1
        )
        batches.append(sentence_embeddings.cpu())

    if not batches:
        return torch.empty((0, model.config.hidden_size))
    return torch.cat(batches, dim=0)
~~~

Ví dụ giả định tokenizer/model đã được khởi tạo và tương thích. Với model sentence embedding chuyên dụng, dùng đúng pooling/head trong model card hoặc API chính thức; không thay pooling tùy tiện. `max_length` và truncation ảnh hưởng tài liệu dài, nên kiểm tra tỷ lệ văn bản bị cắt.

### 11.3. Padding, special tokens và pooling

Masked mean pooling trên đây bao gồm các special tokens có attention mask bằng 1. Có model cần loại CLS/SEP hoặc chỉ pool một span. Nếu loại special tokens, phải cập nhật mask tương ứng. Không dùng padding mask thay cho content mask khi có token đặc biệt cần bỏ.

Với long documents, một vector mean trên toàn bộ token có thể làm loãng đoạn chứa thông tin quan trọng. Các lựa chọn:

- Chunk document, encode từng chunk rồi max/mean aggregate.
- Dùng late interaction/token-level retrieval.
- Dùng hierarchical encoder.
- Dùng long-context encoder đã được huấn luyện phù hợp.

Chọn cách nào phải phản ánh pipeline triển khai và đánh giá end-to-end.

### 11.4. Kiểm tra chất lượng đầu ra

Sau khi trích xuất, kiểm tra:

- Shape đúng \([N,d]\), không có NaN/Inf.
- Vector norm phân phối hợp lý, không toàn 0.
- Input rỗng hoặc chỉ whitespace được xử lý nhất quán.
- Văn bản dài bị truncation theo tỷ lệ nào.
- Batch order được bảo toàn khi ghép output.
- Encoder ở eval mode, không cập nhật weights hoặc dropout ngẫu nhiên.
- Precision/normalization giống giữa corpus indexing và query inference.

Một lỗi rất thường gặp là index tài liệu bằng pooling A nhưng truy vấn bằng pooling B hoặc model checkpoint khác; khi đó cosine similarity không còn nằm trong cùng không gian đã kiểm chứng.

## 12. Robustness, domain shift và transfer

### 12.1. Robustness với biến thể không đổi nghĩa

Embedding nên giữ gần nhau với các biến thể không làm đổi ý nghĩa, ví dụ:

- Lỗi chính tả nhẹ hoặc viết không dấu trong ngôn ngữ có dấu.
- Thay đổi chữ hoa/chữ thường, dấu câu hoặc khoảng trắng.
- Paraphrase tự nhiên.
- Thay đổi thứ tự trình bày không làm đổi nội dung.
- Biến thể viết tắt thường gặp trong miền triển khai.

Có thể đo consistency:

\[
\operatorname{Consistency@}\tau
=\frac{1}{N}\sum_i
\mathbb{1}\left[
\operatorname{cos}(f(x_i),f(\tilde x_i))\geq\tau
\right].
\]

Ngưỡng \(\tau\) phải chọn theo validation và mục tiêu. Consistency cao không đảm bảo phân biệt tốt các câu có ý nghĩa khác nhau; cần thêm hard-negative tests.

### 12.2. Robustness với thay đổi có ý nghĩa

Một embedding tốt cũng cần nhạy với những thay đổi làm đổi ý nghĩa:

- Thay số lượng, ngày tháng, đơn vị hoặc mã sản phẩm.
- Đảo phủ định hoặc quan hệ chủ thể/đối tượng.
- Thay điều kiện hoặc phạm vi.
- Đổi phiên bản phần mềm hoặc chính sách.
- Thay tên thực thể trong câu hỏi.

Ví dụ “hủy đơn trước khi giao” và “hủy đơn sau khi giao” có thể gần từ vựng nhưng khác điều kiện nghiệp vụ. Cần kiểm tra cả invariant pairs và contrastive pairs.

### 12.3. Domain shift

Embedding pretrained trên web tổng quát có thể yếu với văn bản pháp lý, y khoa, mã nguồn, tài liệu sản phẩm hoặc hội thoại nội bộ. Domain shift có thể làm:

- Vocabulary/abbreviation mới.
- Cấu trúc câu và độ dài khác.
- Phân phối nhãn/relevance thay đổi.
- Tên riêng, mã định danh hoặc thuật ngữ chuyên ngành tăng.
- Cosine distribution và nearest-neighbor density thay đổi.

Nên có test theo domain/source/time, không chỉ random split. Báo metric từng nhóm và macro average để thấy nhóm nhỏ bị suy giảm.

### 12.4. Cross-lingual và code-switching

Với embedding đa ngôn ngữ, cần kiểm tra:

- Query và document cùng ngôn ngữ.
- Query và document khác ngôn ngữ.
- Dịch máy so với bản gốc.
- Code-switching trong cùng câu.
- Script, dấu và tokenization khác nhau.

Không suy ra chất lượng tiếng Việt từ kết quả tiếng Anh. Cần benchmark và qrels đủ đại diện cho ngôn ngữ triển khai.

### 12.5. Robustness theo nhóm và fairness

Nếu văn bản đến từ nhiều nhóm người dùng/địa phương/nguồn, embedding có thể phản ánh khác biệt phong cách thay vì nội dung. Đánh giá theo nhóm cần tôn trọng quyền riêng tư và chỉ dùng thuộc tính nhạy cảm khi có căn cứ, quyền sử dụng và mục đích hợp lệ. Báo chênh lệch metric và kiểm tra false positives/negatives; không suy diễn thuộc tính cá nhân từ vector.

### 12.6. Stress tests

Một bộ stress test có thể gồm:

| Nhóm test | Biến đổi | Metric |
| --- | --- | --- |
| Typo/noise | Lỗi gõ, dấu câu, whitespace | Retrieval recall, pair consistency |
| Paraphrase | Diễn đạt lại | STS correlation, Recall@K |
| Negation/number | Đổi phủ định, số, đơn vị | Hard-negative accuracy |
| Long input | Văn bản dài/truncation | Recall theo độ dài |
| Domain shift | Nguồn/miền mới | Macro metrics theo domain |
| Cross-lingual | Khác ngôn ngữ | Cross-lingual Recall@K |
| Temporal drift | Dữ liệu tương lai | Time-split downstream metric |

Mỗi stress test cần có expected behavior và nhãn đáng tin. Không dùng perturbation ngẫu nhiên mà không kiểm tra nó có thật sự giữ/đổi nghĩa theo giả thuyết hay không.

## 13. Hình học embedding và chẩn đoán

### 13.1. Norm distribution

Vector norm có thể ảnh hưởng dot product và nearest-neighbor ranking. Nếu dùng cosine, norm được chuẩn hóa khi tính similarity; nếu dùng inner product, norm trực tiếp ảnh hưởng score. Cần ghi rõ model xuất raw vectors hay normalized vectors.

Có thể thống kê mean, std, percentile của \(\|\boldsymbol z\|_2\), số vector norm gần 0 và phân phối theo class/domain. Norm lớn không tự đồng nghĩa embedding tốt hoặc tự tin.

### 13.2. Anisotropy

Embedding space được gọi là anisotropic khi vector tập trung theo một số hướng hoặc có cosine similarity nền cao giữa nhiều cặp không liên quan. Khi đó nearest neighbors có thể kém phân biệt.

Một phép chẩn đoán đơn giản là lấy ngẫu nhiên các cặp vector khác mẫu và xem phân phối cosine similarity. Nếu nhiều cặp unrelated có cosine cao, không gian có thể bị anisotropy hoặc tập dữ liệu chứa nhiều câu cùng chủ đề.

Các kỹ thuật như mean-centering, whitening hoặc removing top principal components có thể cải thiện một số benchmark, nhưng cũng có thể xóa thông tin hữu ích. Mọi phép biến đổi phải fit trên train/reference theo protocol và đánh giá lại trên downstream validation/test.

### 13.3. Alignment và uniformity

Trong contrastive representation learning, hai trực giác thường được đo:

- **Alignment:** positive pairs có embedding gần nhau.
- **Uniformity:** embedding phủ đều hơn trên hypersphere, tránh co cụm toàn bộ vector vào vùng hẹp.

Alignment tốt mà uniformity kém có thể làm nhiều câu không liên quan cũng gần nhau. Uniformity tốt nhưng alignment kém có thể phân tán cả những cặp cùng nghĩa. Hai metric bổ sung cho nhau nhưng không thay thế downstream task.

### 13.4. Similarity distribution và threshold

Vẽ phân phối cosine của:

- Positive pairs.
- Hard negative pairs.
- Random unrelated pairs.

Nếu hai phân phối chồng lấp nhiều, một threshold duy nhất khó phân biệt. Có thể chọn threshold bằng validation theo chi phí false positive/false negative, nhưng cần kiểm tra calibration và domain shift. Không chuyển threshold giữa model hoặc corpus mà không xác minh.

### 13.5. Nearest-neighbor audit

Ngoài metric, hãy đọc thủ công:

- Top neighbors đúng và sai của query đại diện.
- Những query lớp hiếm.
- Query không có kết quả relevant trong top-K.
- Hubs xuất hiện quá thường xuyên.
- Cặp câu trái nghĩa nhưng có cosine cao.
- Tài liệu đúng nhưng bị chunking/truncation làm mất ngữ cảnh.

Audit cần lấy mẫu có quy tắc (theo class, size, domain, score band), tránh chỉ chọn ví dụ đẹp để minh họa.

## 14. Đánh giá toàn pipeline và chi phí triển khai

### 14.1. Embedding score không phải end-to-end quality

Một hệ thống semantic search thường gồm:

1. Chuẩn hóa và chunk tài liệu.
2. Tạo document embeddings.
3. Xây ANN index.
4. Encode query.
5. Retrieve top-K candidates.
6. Rerank hoặc lọc theo metadata/permission.
7. Trả kết quả và đo feedback.

Embedding benchmark chỉ kiểm tra một phần. Chunking có thể cắt mất câu trả lời; ANN index có thể bỏ neighbor tốt; filter metadata có thể loại tài liệu liên quan; reranker có thể đổi thứ hạng. Cần báo retrieval metric ở từng stage và end-to-end task success nếu có.

### 14.2. ANN index recall

Approximate nearest neighbor (ANN) giảm thời gian tìm kiếm trên corpus lớn bằng index xấp xỉ. Đánh giá ANN nên so với exact nearest neighbors:

\[
\operatorname{ANNRecall@K}
=\frac{|\operatorname{ANNTopK}(q)\cap
\operatorname{ExactTopK}(q)|}{K}.
\]

Đây là recall của index so với exact vector search, **không phải** recall relevance của sản phẩm. Cần báo cả ANNRecall@K và relevance Recall@K để tách lỗi index khỏi lỗi embedding.

### 14.3. Latency và throughput

Đo riêng:

- Query encoding latency.
- ANN search latency.
- Reranking latency.
- End-to-end p50/p95/p99 latency.
- Queries per second dưới concurrency mục tiêu.
- Corpus indexing time và update cost.

Batch throughput có thể cao nhưng single-query latency vẫn lớn. p95/p99 quan trọng khi người dùng nhạy với tail latency.

### 14.4. Memory và chi phí lưu trữ

Nếu lưu \(N\) vector, mỗi vector có chiều \(d\), mỗi phần tử \(b\) byte, bộ nhớ vector thô:

\[
M=Ndb.
\]

Ví dụ 10 triệu vectors, chiều 768, FP32:

\[
10^7\cdot768\cdot4
=30.72\times10^9\text{ bytes}
\approx28.6\text{ GiB}.
\]

Chưa tính index overhead, metadata, replicas, allocator và memory cho model. Quantization có thể giảm bộ nhớ nhưng phải đo recall/quality sau nén.

### 14.5. So sánh chi phí công bằng

Khi so model:

- Cùng corpus, chunking và index type.
- Cùng embedding dimension hoặc báo rõ chênh lệch.
- Cùng precision/quantization protocol.
- Cùng hardware và concurrency.
- Cùng top-K, filtering và reranking.
- Đo cả thời gian indexing và query.

Nếu một model có dimension lớn hơn nhiều, có thể báo cả kết quả raw và trade-off quality-per-byte/latency.

### 14.6. Freshness và cập nhật corpus

Embedding model có thể cần re-embed toàn corpus khi đổi checkpoint, tokenizer hoặc pooling. Với tài liệu thay đổi liên tục, cần đo:

- Thời gian re-index.
- Khả năng cập nhật incremental.
- Đồng bộ vector và metadata.
- Cách xóa tài liệu cũ/thu hồi quyền truy cập.
- Tương thích embedding giữa hai phiên bản model.

Không trộn vector từ hai encoder khác nhau trong cùng index nếu không có phép chuyển đổi/compatibility được kiểm chứng.

## 15. Độ bất định, significance và báo cáo

### 15.1. Một điểm số không đủ

Nếu test chỉ có ít query hoặc ít mẫu lớp hiếm, metric có thể dao động mạnh. Nên báo:

- Số query/mẫu và support theo lớp.
- Mean/std qua nhiều seeds nếu huấn luyện có ngẫu nhiên.
- Confidence interval bằng bootstrap phù hợp đơn vị độc lập.
- Chênh lệch giữa model và baseline, không chỉ điểm tuyệt đối.

### 15.2. Paired bootstrap

Với hai model đánh giá trên cùng query set, có thể bootstrap theo query để ước lượng phân phối chênh lệch metric. Mỗi lần lấy mẫu có hoàn lại các query IDs, tính metric cho cả hai model trên cùng mẫu, rồi lấy chênh lệch. Nếu query phụ thuộc cùng user/document/source, bootstrap theo group thay vì query độc lập.

Không xem p-value là thước đo độ lớn tác động. Cần báo cả effect size và khoảng tin cậy.

### 15.3. Model selection bias

Thử nhiều embedding model, pooling, threshold và preprocessing trên cùng validation có thể overfit validation. Cần:

- Giới hạn search space theo giả thuyết.
- Dùng cross-validation hoặc nested CV khi dữ liệu nhỏ.
- Giữ test cuối độc lập.
- Nếu liên tục cải tiến theo feedback test, tạo benchmark test mới hoặc dùng time-split tương lai.

### 15.4. Bảng báo cáo đề xuất

| Nhóm | Thông tin cần báo |
| --- | --- |
| Model | Tên/checkpoint, revision, tokenizer, embedding dimension |
| Encoding | Pooling, max length, normalization, precision |
| Data | Ngôn ngữ, domain, thời gian, số mẫu/query, split strategy |
| Task | Classification/retrieval/STS/clustering và định nghĩa nhãn |
| Metrics | Macro-F1, Recall@K, MRR, nDCG, Spearman, ARI/NMI... |
| Probe | Linear/MLP/k-NN, hyperparameters và số nhãn |
| Runtime | Hardware, latency, throughput, memory, index size |
| Uncertainty | Seeds, confidence intervals, bootstrap unit |
| Errors | Hard negatives, rare classes, domain/language slices |

### 15.5. Mẫu bảng so sánh

| Model | Linear probe macro-F1 | Retrieval R@10 | MRR@10 | STS Spearman | p95 latency | Vector memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| TF-IDF baseline | Đo thực tế | — | — | — | Đo thực tế | Đo thực tế |
| Encoder A frozen | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Encoder B frozen | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Encoder A fine-tuned | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |

Các ô “Đo thực tế” là chỗ điền số liệu sau khi chạy benchmark, không phải kết quả mẫu. Dấu “—” nghĩa là metric không phù hợp baseline đó hoặc cần thiết kế thêm pipeline; không tự điền 0.

### 15.6. Kết luận từ nhiều metric

Giả sử model A tốt hơn trên STS nhưng model B tốt hơn trên retrieval. Quyết định phải dựa vào tác vụ sản phẩm và constraints. Có thể chọn B cho search, A cho similarity scoring, hoặc dùng bi-encoder B + reranker khác nếu quality/latency cho phép. Không gộp mọi metric thành một score tùy ý nếu không có trọng số phản ánh yêu cầu sản phẩm.

## 16. Bài tập thực hành và tự đối chiếu

Hãy tự giải trước khi xem phần đáp án. Các số liệu là giả định để luyện tư duy và phép tính, không phải kết quả benchmark.

### Bài 1 — Chọn protocol đánh giá

Bạn xây semantic search cho kho tài liệu hướng dẫn. Mỗi câu hỏi có thể có nhiều đoạn trả lời đúng; tài liệu được cập nhật theo thời gian và có nhiều phiên bản gần trùng. Đề xuất split, qrels và metric chính. Giải thích vì sao random split theo chunk có nguy cơ leakage.

### Bài 2 — Linear probe

Một frozen embedding đạt train accuracy 99% nhưng validation macro-F1 thấp. Nêu ít nhất bốn nguyên nhân có thể xảy ra và các bước kiểm tra trước khi kết luận embedding kém.

### Bài 3 — k-NN và self-match

Bạn tính neighborhood purity@5 trên chính tập embedding dùng làm reference và không loại query khỏi neighbor list. Vì sao kết quả bị cao giả tạo? Đề xuất hai cách đánh giá đúng hơn.

### Bài 4 — Retrieval metrics

Một query có relevant documents \(\{A,B,D\}\), hệ thống trả top-5 \([C,A,E,B,F]\).

1. Tính Recall@5, Precision@5 và HitRate@5.
2. Tính reciprocal rank.
3. Vì sao chưa thể tính nDCG chính xác nếu không biết relevance grades (trừ khi giả định binary)?

### Bài 5 — STS correlation

Model A có Spearman 0.86, Pearson 0.62; model B có Spearman 0.82, Pearson 0.79. Nếu mục tiêu là xếp thứ tự độ tương đồng, model nào có vẻ phù hợp hơn? Nếu cần score số gần với human scale, cần thêm kiểm tra gì?

### Bài 6 — Classification imbalance

Test set có 900 mẫu lớp A và 100 mẫu lớp B. Mô hình dự đoán đúng 870 mẫu A và 20 mẫu B.

1. Tính accuracy.
2. Tính precision/recall/F1 của lớp B.
3. Vì sao accuracy có thể tạo ấn tượng tốt hơn chất lượng thực?

### Bài 7 — Clustering

KMeans đạt silhouette 0.42, ARI 0.18 và NMI 0.55. Diễn giải vì sao các metric có thể khác nhau và nêu hai kiểm tra định tính cần làm.

### Bài 8 — Visualization

Một biểu đồ t-SNE cho thấy 5 cụm tách biệt rất đẹp. Có thể kết luận embedding phân loại 5 lớp tốt không? Nêu ít nhất bốn yếu tố có thể làm biểu đồ gây hiểu nhầm và các phép đo downstream cần bổ sung.

### Bài 9 — Domain shift

Embedding đạt Recall@10 0.88 trên tài liệu web nhưng 0.54 trên tài liệu hỗ trợ khách hàng tiếng Việt có nhiều viết tắt. Đề xuất kế hoạch chẩn đoán, benchmark bổ sung và phương án adaptation.

### Bài 10 — Chi phí vector

Kho có 5 triệu vectors, mỗi vector 1024 chiều, lưu FP16 (2 byte/phần tử).

1. Tính bộ nhớ vector thô theo byte và GiB (\(1\ \mathrm{GiB}=2^{30}\) byte).
2. Nêu ba thành phần làm tổng memory thực tế cao hơn.
3. Nếu quantize xuống 8-bit, bộ nhớ vector thô thay đổi thế nào và cần đánh giá gì?

### Bài 11 — Chọn model cho sản phẩm

Model A có macro-F1 classification cao hơn 2 điểm, nhưng retrieval Recall@10 thấp hơn 8 điểm và p95 latency cao gấp đôi model B. Sản phẩm là hệ thống tìm kiếm tài liệu. Hãy chọn model hoặc đề xuất thử nghiệm tiếp theo và giải thích.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Nên group theo document/version hoặc nguồn và dùng time split nếu mục tiêu là truy hồi tài liệu hiện hành từ dữ liệu quá khứ. Qrels cho mỗi query cần liệt kê tất cả đoạn/tài liệu relevant và grade nếu có nhiều mức. Metric chính có thể là Recall@K và nDCG@K/MRR tùy việc cần tìm đủ evidence hay kết quả đầu tiên. Random split theo chunk có thể đưa chunk cùng tài liệu/phiên bản vào cả train và test, khiến model ghi nhớ nội dung gần trùng.

**Bài 2.** Nguyên nhân: overfitting probe, class imbalance, split leakage ngược/khác domain, regularization chưa phù hợp, nhãn nhiễu, support validation ít, preprocessing lệch hoặc distribution shift. Kiểm tra confusion matrix/per-class support, learning curves, group split, baseline majority/TF-IDF, chuẩn hóa, regularization trên validation và nhiều seeds.

**Bài 3.** Query tự xuất hiện trong neighbor list với similarity tối đa và cùng nhãn, nên gần như chắc chắn đóng góp một neighbor đúng. Cách sửa: dùng held-out queries với train/reference set; hoặc leave-one-out loại chính sample khỏi candidates trước khi tìm k neighbors.

**Bài 4.** Recall@5 \(=2/3\), Precision@5 \(=2/5\), HitRate@5 \(=1\). Relevant đầu tiên ở rank 2 nên RR \(=1/2\). nDCG cần grade của A, B, D; nếu chỉ biết relevant/irrelevant, có thể tính binary nDCG theo giả định tất cả relevant có grade 1.

**Bài 5.** Với mục tiêu xếp thứ tự, A có Spearman cao hơn nên có vẻ phù hợp hơn. Nếu cần score gần human scale, kiểm tra Pearson, calibration curve, MAE/MSE sau ánh xạ thang điểm được fit trên validation và đánh giá test độc lập.

**Bài 6.** Accuracy \(=(870+20)/1000=\boxed{89\%}\). Với lớp B: TP=20, FP=30 (A bị dự đoán B), FN=80. Precision \(=20/50=\boxed{0.40}\); recall \(=20/100=\boxed{0.20}\); F1 \(=2(0.4)(0.2)/(0.6)=\boxed{0.2667}\). Accuracy bị lớp A chi phối và che việc bỏ sót 80% lớp B.

**Bài 7.** Silhouette đo compactness/separation theo distance, ARI/NMI so cluster với labels ngoài; taxonomy có thể không trùng cấu trúc hình học. NMI có normalization khác ARI và có thể phản ứng khác với over/under-clustering. Audit nearest neighbors, ví dụ từng cluster, cluster size, outliers và nhãn đa chủ đề.

**Bài 8.** Không. t-SNE phụ thuộc perplexity, seed, initialization, sampling; khoảng cách global, diện tích cụm và gap có thể méo; màu/nhãn có thể vô tình tham gia lựa chọn; outliers có thể bị bỏ. Cần linear probe, per-class metrics, retrieval/STS theo tác vụ và kiểm tra nearest neighbors.

**Bài 9.** Audit tokenizer, viết tắt, truncation và qrels; chia test theo thời gian/nguồn; báo Recall@K theo query type/domain. Tạo benchmark hard negatives và query tiếng Việt có viết tắt; so BM25 và multilingual/domain model; thử domain-adaptive fine-tuning hoặc contrastive training với positives/hard negatives đã kiểm tra. Chọn trên validation, giữ test mới độc lập.

**Bài 10.** Vector count \(=5\cdot10^6\cdot1024\cdot2=10\,240\,000\,000\) bytes, xấp xỉ \(\boxed{9.54\text{ GiB}}\). Tổng memory còn index graph/codebooks, metadata, replicas, allocator và model. FP16 xuống INT8 giảm phần vector thô còn một nửa, khoảng 4.77 GiB; cần đo ANN recall/relevance Recall@K, ranking, latency và ảnh hưởng quantization.

**Bài 11.** Với sản phẩm search, B đang tốt hơn ở metric chính và latency. Có thể chọn B làm baseline, sau đó kiểm tra reranker hoặc adaptation nếu classification cũng là nhu cầu. Nếu classification chỉ là metric phụ, không nên chọn A chỉ vì macro-F1 cao hơn. So sánh end-to-end trên cùng corpus/index/hardware và kiểm tra p95/p99 latency.

</details>

## 17. Checklist đánh giá embedding

- [ ] Đã xác định tác vụ downstream và định nghĩa “relevant/positive” rõ ràng.
- [ ] Đã chọn đúng đơn vị mẫu: câu, chunk, tài liệu hoặc query-document pair.
- [ ] Đã chia train/validation/test theo group/time/domain khi cần.
- [ ] Đã kiểm tra exact và near duplicates giữa các split.
- [ ] Đã cố định tokenizer, pooling, truncation, normalization và precision.
- [ ] Có baseline TF-IDF/BM25 hoặc model tham chiếu phù hợp.
- [ ] Có frozen linear probe và/hoặc k-NN để đo biểu diễn gốc.
- [ ] Retrieval có qrels đầy đủ, Recall@K/MRR/nDCG phù hợp.
- [ ] STS/paraphrase có nhãn đáng tin và hard negatives.
- [ ] Classification báo per-class, macro-F1 và confusion matrix.
- [ ] Clustering báo cả internal và external metrics khi phù hợp.
- [ ] Visualization chỉ dùng exploratory, không làm bằng chứng chất lượng duy nhất.
- [ ] Đã kiểm tra robustness, domain/language/time shift và nearest-neighbor errors.
- [ ] Đã đo norm, anisotropy, hubness khi có dấu hiệu hình học bất thường.
- [ ] Đã đánh giá end-to-end, ANN recall, latency, throughput và memory.
- [ ] Hyperparameters/threshold được chọn trên validation; test giữ độc lập.
- [ ] Có số lượng mẫu, seeds, confidence intervals và phân tích lỗi.
- [ ] Lưu checkpoint, revision, preprocessing và cấu hình để tái lập.

**Kết luận:** Trực quan hóa giúp nhìn một số cấu trúc của embedding, nhưng không chứng minh vector hữu ích cho sản phẩm. Cần đưa embedding vào downstream tasks phù hợp: linear probe/k-NN cho khả năng phân tách, Recall@K/MRR/nDCG cho retrieval, Spearman/Pearson cho STS, macro-F1 cho classification và ARI/NMI cho clustering. Giao thức split, deduplication, pooling và metric phải phản ánh đúng dữ liệu triển khai. Cuối cùng, đánh giá cả robustness, domain shift, latency, memory và uncertainty để chọn embedding model theo **chất lượng tác vụ thực tế**, không theo một biểu đồ 2D đẹp.

