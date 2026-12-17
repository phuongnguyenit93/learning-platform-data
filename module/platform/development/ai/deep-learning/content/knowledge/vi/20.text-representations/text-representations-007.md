# Thiết kế mô hình phân loại văn bản và phân loại đa nhãn

Phân loại văn bản là bài toán ánh xạ một đoạn văn bản thành một hoặc nhiều nhãn có ý nghĩa. Ví dụ, hệ thống có thể phân loại email thành “spam” hoặc “không spam”, gán chủ đề cho bài báo, nhận diện cảm xúc trong phản hồi khách hàng hoặc gắn nhiều nhóm nội dung cho cùng một tài liệu. Cách thiết kế mô hình phụ thuộc trước hết vào **quan hệ giữa các nhãn**: mỗi văn bản chỉ thuộc một lớp trong các lớp loại trừ nhau, hay có thể đồng thời thuộc nhiều lớp.

Với **single-label classification**, mô hình thường tạo một phân phối softmax trên các lớp loại trừ nhau. Với **multi-label classification**, mỗi nhãn là một quyết định nhị phân riêng, thường dùng sigmoid và Binary Cross-Entropy. Nhầm hai bài toán này dẫn tới target, loss, cách giải mã và metric không phù hợp.

Bài học thuộc chương **Biểu diễn văn bản** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này trình bày pipeline dữ liệu, các cách biểu diễn văn bản, thiết kế classifier, xử lý mất cân bằng nhãn, chọn threshold, đánh giá và triển khai bằng PyTorch.

Sau bài học, người học có thể:

1. Phân biệt single-label, binary và multi-label text classification.
2. Xây dựng taxonomy nhãn, annotation guideline và dữ liệu train/validation/test phù hợp.
3. So sánh TF-IDF, embedding tĩnh, CNN/RNN và Transformer encoder.
4. Chọn output layer, target format và loss phù hợp với cấu trúc nhãn.
5. Xử lý class imbalance, nhãn hiếm và nhãn chưa được xác minh.
6. Chọn threshold cho multi-label bằng validation và báo metric micro/macro/per-class.
7. Cài đặt, huấn luyện, đánh giá và lưu một mô hình văn bản có thể tái lập.

## 1. Bài toán phân loại văn bản

Đầu vào là văn bản \(x\), có thể là một câu, đoạn, email, bài viết, ticket hỗ trợ hoặc tài liệu dài. Đầu ra là nhãn hoặc tập nhãn:

\[
f_\theta(x)\rightarrow \hat y.
\]

Ví dụ:

| Văn bản | Bài toán | Nhãn |
|---|---|---|
| “Đơn hàng của tôi chưa được giao.” | Single-label intent classification | `delivery_issue` |
| “Sản phẩm rất tốt, giao hàng nhanh.” | Sentiment classification | `positive` |
| “Ứng dụng bị treo khi thanh toán.” | Multi-label issue tagging | `bug`, `payment` |
| “Bài viết nói về học sâu và xử lý ảnh.” | Multi-label topic classification | `deep_learning`, `computer_vision` |
| “Yêu cầu hoàn tiền vì nhận sai sản phẩm.” | Multi-label support routing | `refund`, `wrong_item` |

Một văn bản có thể có nhiều thông tin đồng thời. Vì vậy, trước khi chọn mô hình, cần hỏi: **các nhãn có loại trừ nhau không?** Nếu câu trả lời là không, softmax một nhãn có thể ép mô hình chọn một lớp trong khi thực tế có nhiều lớp cùng đúng.

## 2. Single-label, binary và multi-label

### 2.1. Single-label multi-class

Mỗi văn bản thuộc đúng một trong \(K\) lớp loại trừ nhau:

\[
y\in\{0,1,\ldots,K-1\}.
\]

Ví dụ phân loại một ticket vào một trong các nhóm `billing`, `technical`, `shipping`, `account`. Nếu quy tắc nghiệp vụ bắt buộc mỗi ticket chỉ có một nhóm chính, đây là single-label multi-class.

Mô hình trả \(K\) logits:

\[
\ell\in\mathbb R^K,\qquad
p_k=\frac{e^{\ell_k}}{\sum_{j=1}^{K}e^{\ell_j}}.
\]

Softmax tạo phân phối có tổng bằng 1; dự đoán thường là lớp có xác suất lớn nhất.

### 2.2. Binary classification

Mỗi văn bản thuộc một trong hai lớp, ví dụ spam/ham. Có thể dùng:

- Hai logits và `CrossEntropyLoss`, target là class index 0/1.
- Một logit và `BCEWithLogitsLoss`, target là float 0/1.

Hai cách đều hợp lệ nếu output, target và loss khớp nhau. Bài học này dùng \(K\) logits cho single-label multi-class để thống nhất ví dụ.

### 2.3. Multi-label classification

Một văn bản có thể có bất kỳ tập con nhãn nào trong \(K\) nhãn:

\[
y\in\{0,1\}^{K}.
\]

Ví dụ ticket vừa là `payment`, vừa là `bug`, vừa là `mobile_app`. Mỗi nhãn được xem như một quyết định nhị phân:

\[
p_k=\sigma(\ell_k)=\frac{1}{1+e^{-\ell_k}}.
\]

Các xác suất sigmoid không cần cộng thành 1. Nhiều nhãn có thể đồng thời có xác suất cao.

### 2.4. Bảng phân biệt

| Đặc điểm | Single-label multi-class | Multi-label |
|---|---|---|
| Số nhãn đúng mỗi văn bản | Chính xác một | Có thể từ 0 đến \(K\) |
| Target | Class index `[B]` | Multi-hot `[B,K]` |
| Output | \(K\) logits | \(K\) logits |
| Chuyển đổi | Softmax | Sigmoid từng nhãn |
| Loss thường dùng | CrossEntropyLoss | BCEWithLogitsLoss |
| Quyết định | Argmax | Threshold từng nhãn hoặc top-K |
| Tổng xác suất | Bằng 1 sau softmax | Không bị ràng buộc |

Không nên chọn multi-label chỉ vì dữ liệu có nhiều cột nhãn. Cần xác định ý nghĩa nghiệp vụ: các cột có phải các thuộc tính độc lập có thể đồng thời đúng, hay là các lựa chọn loại trừ nhau được lưu dưới dạng one-hot?

~~~mermaid
flowchart TD
    A["Văn bản"] --> B["Tokenizer / text representation"]
    B --> C["Encoder / feature extractor"]
    C --> D["K logits"]
    D --> E{"Quan hệ nhãn?"}
    E -->|"Đúng một lớp"| F["Softmax + argmax"]
    E -->|"Nhiều nhãn cùng đúng"| G["Sigmoid từng nhãn"]
    F --> H["Một class ID"]
    G --> I["Threshold / top-K"]
    I --> J["Tập nhãn"]
~~~

## 3. Thiết kế taxonomy và định nghĩa nhãn

Chất lượng phân loại phụ thuộc mạnh vào định nghĩa nhãn. Trước khi gán nhãn, cần xác định:

- Tên và mô tả từng lớp.
- Điều kiện để một văn bản được gán nhãn.
- Ví dụ dương tính, âm tính và trường hợp ranh giới.
- Nhãn có loại trừ nhau hay có thể đồng thời đúng.
- Có cho phép văn bản không thuộc nhãn nào không?
- Có nhãn cha/con hoặc quan hệ phân cấp không?
- Cách xử lý văn bản thiếu ngữ cảnh, mơ hồ hoặc ngoài phạm vi.

Ví dụ taxonomy support:

| Nhãn | Định nghĩa | Ví dụ dương tính |
|---|---|---|
| `billing` | Vấn đề liên quan hóa đơn, khoản thu hoặc thanh toán | “Tôi bị trừ tiền hai lần.” |
| `refund` | Yêu cầu trả lại tiền | “Tôi muốn hoàn tiền đơn này.” |
| `delivery` | Vấn đề giao/nhận hàng | “Đơn vẫn chưa đến.” |
| `technical` | Lỗi kỹ thuật của ứng dụng/dịch vụ | “Ứng dụng bị treo khi mở.” |

Một ticket “Tôi bị trừ tiền hai lần và muốn hoàn lại” có thể mang cả `billing` và `refund`. Nếu taxonomy quy định như vậy, đây là multi-label.

### 3.1. Nhãn phân cấp

Nhãn có thể có quan hệ cha/con, ví dụ:

- `technical`
  - `login_error`
  - `payment_error`
- `delivery`
  - `late_delivery`
  - `damaged_package`

Nếu gán `payment_error`, có thể cần suy ra `technical` theo quy tắc phân cấp. Khi đó, các nhãn không hoàn toàn độc lập. Có thể dùng multi-label sigmoid baseline, nhưng cần kiểm tra ràng buộc phân cấp khi giải mã và đánh giá. Một lựa chọn khác là mô hình phân loại phân cấp hoặc loss có xét quan hệ nhãn.

## 4. Nhãn âm, nhãn không biết và nhãn thiếu

Trong multi-label, giá trị 0 thường có nghĩa **đã xác nhận nhãn không áp dụng**. Nhưng dữ liệu thực tế có thể chứa nhãn chưa được người gán nhãn kiểm tra. Không được tự động xem “không có annotation” là negative.

Phân biệt:

- **Positive (1):** có bằng chứng nhãn đúng.
- **Negative (0):** đã xác minh nhãn không đúng.
- **Unknown/unlabeled:** chưa biết hoặc chưa kiểm tra.

Ví dụ, một bài viết được gán `sports`, nhưng người gán nhãn chưa xem xét có thuộc `health` hay không. Nếu biến mọi nhãn còn lại thành 0, mô hình sẽ bị phạt khi dự đoán đúng một nhãn chưa được annotation.

Nếu có unknown labels, cần lưu **known-label mask** riêng. Loss chỉ tính trên các nhãn đã được xác minh. Cũng có thể dùng positive-unlabeled learning khi dữ liệu chỉ xác nhận positive nhưng không xác nhận negative; đây là một bài toán khác với BCE multi-label thông thường.

## 5. Thu thập và chia dữ liệu

Một bộ dữ liệu có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| `text` | Văn bản gốc |
| `labels` | Một class ID hoặc danh sách label IDs |
| `sample_id` | ID duy nhất của mẫu |
| `source_id` | Nguồn, khách hàng, thread, tài liệu gốc hoặc phiên |
| `timestamp` | Thời điểm phát sinh nếu dữ liệu có thứ tự thời gian |
| `language` | Ngôn ngữ/biến thể ngôn ngữ |
| `annotator` | Người gán nhãn, nếu được phép lưu |
| `annotation_status` | Nhãn đã xác minh, chưa rõ hoặc cần adjudication |

### 5.1. Chia train/validation/test trước khi augmentation

Nên chia dữ liệu gốc trước khi tạo paraphrase, oversampling hoặc augmentation. Các bản sao gần giống của cùng ticket/tài liệu không nên lọt vào cả train và test.

Chọn split theo mục tiêu:

- **Random stratified split:** phù hợp khi mẫu độc lập và phân bố tương lai tương tự hiện tại.
- **Group split:** giữ các mẫu cùng khách hàng, thread, tài liệu gốc hoặc nguồn trong một split để kiểm tra tổng quát hóa sang nhóm mới.
- **Time split:** train trên quá khứ, validation/test trên thời gian sau nếu triển khai dự báo dữ liệu tương lai.

Với multi-label, stratification phức tạp hơn vì mỗi mẫu có nhiều nhãn. Có thể dùng iterative stratification hoặc quy trình chia nhóm có kiểm soát; sau split cần kiểm tra support từng nhãn. Không nên nhân bản mẫu hiếm vào test để “cân bằng” test.

### 5.2. Tránh leakage từ preprocessing

Các bước học từ dữ liệu như TF-IDF vocabulary/IDF, feature selection, imputation, normalization, oversampling và threshold tuning phải fit/chọn bằng train hoặc validation phù hợp. Không fit IDF hoặc chọn threshold bằng test cuối.

Nếu dữ liệu có bản sao, template, câu trả lời trích dẫn hoặc cùng nội dung trong nhiều nguồn, cần kiểm tra near-duplicate leakage. Với văn bản, exact duplicate check thường chưa đủ; có thể cần fingerprint hoặc similarity screening rồi audit thủ công.

## 6. Tiền xử lý và tokenization

Pipeline thường chuyển văn bản thành chuỗi token:

\[
\text{text}\rightarrow(t_1,t_2,\ldots,t_T)
\rightarrow\text{token IDs}.
\]

Các bước có thể gồm:

1. Chuẩn hóa Unicode và xử lý encoding lỗi.
2. Xử lý khoảng trắng, xuống dòng và ký tự điều khiển.
3. Tokenize theo từ, subword, byte hoặc character.
4. Ánh xạ token sang ID; dành ID cho PAD, UNK và special tokens nếu cần.
5. Truncate hoặc chunk văn bản dài.
6. Pad batch và tạo attention/length masks.

Không nên xóa dấu câu, chữ hoa, emoji, URL hoặc số một cách máy móc. Những thành phần này có thể mang tín hiệu: “KHÔNG HÀI LÒNG”, “!!!”, mã đơn hàng, số phiên bản hoặc emoji cảm xúc. Tiền xử lý cần dựa trên ngôn ngữ và tác vụ.

### 6.1. Tokenization theo từ

Word-level tokenizer đơn giản, dễ giải thích nhưng vocabulary lớn và gặp từ chưa biết. Với tiếng Việt, tách từ có thể cần công cụ phù hợp vì khoảng trắng không luôn tương ứng ranh giới từ đơn. Cần thống nhất tokenizer giữa train và inference.

### 6.2. Subword tokenization

BPE, WordPiece hoặc SentencePiece chia từ thành đơn vị con. Ưu điểm:

- Giảm vấn đề từ chưa từng xuất hiện.
- Chia sẻ đơn vị giữa từ phổ biến và biến thể.
- Có thể hỗ trợ đa ngôn ngữ tùy dữ liệu tokenizer.

Đổi lại, một từ có thể thành nhiều token; độ dài chuỗi và cách truncate cần được đo theo token chứ không chỉ theo số từ/ký tự.

### 6.3. Vocabulary và special tokens

Một số token thường gặp:

- `PAD`: padding cho batch.
- `UNK`: token ngoài vocabulary trong tokenizer word-level.
- `BOS`/`EOS`: bắt đầu/kết thúc chuỗi nếu kiến trúc cần.
- `CLS`: token tổng hợp cho một số encoder classifier.
- `SEP`: phân tách đoạn/câu trong một số mô hình.

ID và semantics của special tokens phụ thuộc tokenizer/model. Không được tự gán ID mới khi dùng pretrained tokenizer; hãy lấy đúng ID từ tokenizer đi kèm checkpoint.

## 7. Xử lý văn bản dài và nhiều đoạn

Nếu văn bản dài hơn context window:

- **Truncate:** giữ đầu/cuối hoặc phần quan trọng theo quy tắc được xác định trước.
- **Chunking:** chia tài liệu thành các đoạn, phân loại từng đoạn rồi tổng hợp.
- **Hierarchical model:** encode từng chunk rồi encode chuỗi biểu diễn chunk.
- **Long-context model:** dùng kiến trúc/attention hỗ trợ context dài hơn.

Với chunking, cần quyết định nhãn gắn ở cấp tài liệu hay cấp đoạn. Nếu nhãn tài liệu là “có chứa chủ đề X”, một chunk không có X không nhất thiết là negative cho nhãn tài liệu. Không sao chép nhãn tài liệu xuống mọi chunk mà không kiểm tra semantics.

### 7.1. Tổng hợp dự đoán theo chunk

Một số cách:

- Mean/max pooling trên chunk embeddings rồi dùng classifier cấp tài liệu.
- Attention pooling học trọng số từng chunk.
- Quy tắc max probability: tài liệu có nhãn nếu ít nhất một chunk có nhãn đó.
- Noisy-OR: tổng hợp xác suất nhiều chunk theo giả định xác suất độc lập (giả định này thường chỉ là xấp xỉ).

Quy tắc tổng hợp phải được chọn trên validation và đánh giá ở cấp tài liệu nếu sản phẩm đưa ra quyết định ở cấp tài liệu.

## 8. Các cách biểu diễn văn bản

### 8.1. Bag of Words

Bag of Words (BoW) đếm số lần xuất hiện của token, không giữ thứ tự:

\[
x=[c_1,c_2,\ldots,c_V],
\]

trong đó \(c_j\) là số lần token \(j\) xuất hiện và \(V\) là vocabulary size.

BoW đơn giản, nhanh và thường là baseline hữu ích cho dữ liệu vừa/nhỏ. Tuy nhiên, nó không biểu diễn tốt ngữ cảnh, thứ tự từ hoặc phủ định phức tạp.

### 8.2. TF-IDF

TF-IDF tăng trọng số cho token xuất hiện nhiều trong một văn bản nhưng ít phổ biến trên toàn corpus:

\[
\operatorname{tfidf}(t,d)
=\operatorname{tf}(t,d)\cdot
\left(\log\frac{1+N}{1+\operatorname{df}(t)}+1\right).
\]

Trong đó \(N\) là số văn bản và \(\operatorname{df}(t)\) là số văn bản chứa token \(t\). Đây là một dạng smoothed IDF thường dùng; công thức thực tế có nhiều biến thể về TF, smoothing và normalization.

TF-IDF kết hợp Logistic Regression hoặc Linear SVM là baseline mạnh, dễ huấn luyện và dễ kiểm tra. Vocabulary và IDF phải fit trên train, sau đó áp dụng nguyên trạng cho validation/test.

### 8.3. Embedding tĩnh

Word2Vec, GloVe hoặc FastText ánh xạ token thành vector dense:

\[
e_t\in\mathbb R^d.
\]

Một văn bản có thể được biểu diễn bằng mean/max pooling các word embeddings hoặc đưa qua mạng tuần tự. Embedding tĩnh gọn hơn one-hot/BoW dày, nhưng cùng một từ thường có vector không đổi theo ngữ cảnh; FastText có thể tận dụng subword để xử lý từ hiếm tốt hơn.

### 8.4. Contextual embeddings

Transformer encoder tạo biểu diễn phụ thuộc ngữ cảnh:

\[
H=[h_1,\ldots,h_T],\qquad h_t\in\mathbb R^d.
\]

Token “bank” trong hai câu khác nhau có thể có hidden state khác nhau nhờ context. Có thể dùng:

- Fine-tune toàn bộ encoder cùng classification head.
- Freeze encoder, trích xuất embeddings rồi train head.
- Fine-tune một phần layer hoặc dùng parameter-efficient tuning.

Fine-tune thường thích nghi tốt hơn với domain/task khi có dữ liệu và compute phù hợp; freeze có thể tiết kiệm compute và giảm nguy cơ overfit ở tập rất nhỏ. Cần kiểm tra validation.

## 9. Kiến trúc classifier từ đơn giản đến phức tạp

| Kiến trúc | Biểu diễn | Ưu điểm | Hạn chế |
|---|---|---|---|
| TF-IDF + Linear | Sparse n-gram features | Nhanh, baseline mạnh, dễ giải thích | Ngữ cảnh hạn chế |
| Embedding + mean pooling | Trung bình token embeddings | Gọn, nhanh | Mất thứ tự |
| Text CNN | N-gram features qua convolution | Bắt cụm từ cục bộ, song song | Ngữ cảnh dài hạn hạn chế |
| RNN/GRU/LSTM | Trạng thái tuần tự | Giữ thứ tự, có thể xử lý chuỗi biến độ dài | Tính toán tuần tự, khó phụ thuộc rất dài |
| Transformer encoder | Self-attention hai chiều | Ngữ cảnh phong phú, tận dụng pretrained models | Chi phí theo độ dài context, cần tokenizer/checkpoint |

Không có thứ bậc luôn đúng. TF-IDF có thể vượt mô hình neural khi dữ liệu nhỏ, tín hiệu từ khóa rõ hoặc pretrained domain mismatch. Transformer thường có lợi khi ngữ cảnh, từ đồng nghĩa và quan hệ xa quan trọng, nhưng cần benchmark trên dữ liệu thật.

### 9.1. TF-IDF + Logistic Regression baseline

~~~python
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

single_label_baseline = Pipeline([
    ("tfidf", TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=2,
        max_features=100_000,
        sublinear_tf=True,
    )),
    ("classifier", LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
    )),
])

# X_train, y_train là văn bản và class index.
single_label_baseline.fit(X_train, y_train)
predictions = single_label_baseline.predict(X_valid)
~~~

`Pipeline` đảm bảo TF-IDF được fit trong bước fit trên train rồi dùng cùng vocabulary/IDF khi predict. `class_weight="balanced"` là một baseline cho single-label; với multi-label, cần cấu hình One-vs-Rest hoặc classifier hỗ trợ nhiều binary outputs.

### 9.2. TF-IDF cho multi-label

Một baseline đơn giản là One-vs-Rest Logistic Regression:

~~~python
from sklearn.multiclass import OneVsRestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

multi_label_baseline = Pipeline([
    ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2)),
    ("classifier", OneVsRestClassifier(
        LogisticRegression(max_iter=1000)
    )),
])

# Y_train có shape [N, K], giá trị 0/1 đã được xác minh.
multi_label_baseline.fit(X_train, Y_train)
probabilities = multi_label_baseline.predict_proba(X_valid)
~~~

Threshold mặc định của `predict` có thể không phù hợp với từng nhãn; cần chọn threshold trên validation. Cấu hình `class_weight` và calibration phụ thuộc estimator bên trong và cần được kiểm tra theo phiên bản scikit-learn.

## 10. Thiết kế output head

Giả sử encoder tạo vector văn bản \(z\in\mathbb R^d\). Classification head tuyến tính:

\[
\ell=Wz+b.
\]

Với \(K\) nhãn, \(W\in\mathbb R^{K\times d}\), logits \(\ell\in\mathbb R^K\). Sự khác nhau giữa single-label và multi-label nằm chủ yếu ở cách diễn giải logits, target và loss.

### 10.1. Single-label head

\[
\hat p_k=\operatorname{softmax}(\ell)_k.
\]

Chọn:

\[
\hat y=\arg\max_k\hat p_k.
\]

Một mẫu có đúng một class index. Nếu cần abstain khi không chắc chắn, có thể thêm policy dựa trên confidence hoặc margin, nhưng threshold/policy phải được chọn trên validation.

### 10.2. Multi-label head

\[
\hat p_k=\sigma(\ell_k).
\]

Chọn nhãn:

\[
\hat y_k=\mathbb 1[\hat p_k\ge \tau_k].
\]

Threshold \(\tau_k\) có thể dùng chung hoặc riêng theo nhãn. Không có ràng buộc tổng xác suất bằng 1. Một văn bản có thể nhận 0, 1 hoặc nhiều nhãn.

### 10.3. Output không nên thêm activation trước loss logits

Với `CrossEntropyLoss`, truyền logits thô; loss đã tính log-softmax ổn định số. Với `BCEWithLogitsLoss`, truyền logits thô; loss kết hợp sigmoid và BCE. Chỉ áp softmax/sigmoid khi cần xác suất để đánh giá, chọn nhãn hoặc phục vụ downstream.

## 11. Loss cho single-label và multi-label

### 11.1. Cross-Entropy cho single-label

Với nhãn đúng \(y\) và logits \(\ell_1,\ldots,\ell_K\):

\[
\mathcal L_{\mathrm{CE}}
=-\log\frac{e^{\ell_y}}{\sum_{k=1}^{K}e^{\ell_k}}.
\]

PyTorch:

~~~python
import torch.nn as nn

criterion = nn.CrossEntropyLoss()
logits = model(input_ids)  # [B, K], logits thô
targets = torch.tensor([0, 2, 1, 0], dtype=torch.long)  # [B]
loss = criterion(logits, targets)
~~~

Target phải là class index kiểu `long` trong khoảng hợp lệ; không cần one-hot khi dùng cách thông thường này.

### 11.2. Binary Cross-Entropy cho multi-label

Với từng nhãn \(k\), xác suất dự đoán \(p_k=\sigma(\ell_k)\) và target \(y_k\in\{0,1\}\):

\[
\mathcal L_k=
-y_k\log p_k-(1-y_k)\log(1-p_k).
\]

Loss tổng thường lấy trung bình trên batch và nhãn:

\[
\mathcal L_{\mathrm{BCE}}
=\frac{1}{BK}\sum_{i=1}^{B}\sum_{k=1}^{K}\mathcal L_{i,k}.
\]

PyTorch:

~~~python
import torch
import torch.nn as nn

criterion = nn.BCEWithLogitsLoss()
logits = model(input_ids)  # [B, K]
targets = torch.tensor([
    [1., 0., 1.],
    [0., 1., 0.],
    [1., 1., 0.],
    [0., 0., 1.],
])
loss = criterion(logits, targets)
~~~

Target cần float và cùng shape với logits. `BCEWithLogitsLoss` ổn định số hơn cách tự áp sigmoid rồi dùng `BCELoss` trong train.

### 11.3. Khi nào dùng softmax và khi nào dùng sigmoid?

Ví dụ một ticket vừa là `billing` vừa là `refund`:

- Softmax buộc hai xác suất cạnh tranh và tổng bằng 1; nếu hai nhãn cùng đúng thì biểu diễn này sai giả định.
- Sigmoid cho mỗi nhãn một xác suất riêng; cả `billing` và `refund` có thể cùng vượt threshold.

Ngược lại, nếu ticket bắt buộc có đúng một nhóm chính, sigmoid có thể tạo ra không nhãn nào hoặc nhiều nhãn, trái quy tắc nghiệp vụ. Khi đó softmax/argmax phù hợp hơn.

## 12. Mất cân bằng lớp và nhãn hiếm

Văn bản thực tế thường có phân bố lệch: một số lớp phổ biến, trong khi nhãn như `fraud`, `safety_issue` hoặc `rare_fault` rất hiếm. Accuracy cao vẫn có thể che giấu việc mô hình không phát hiện được lớp quan trọng.

### 12.1. Class weighting cho single-label

`CrossEntropyLoss(weight=...)` cho phép tăng trọng số lớp hiếm:

~~~python
class_weights = torch.tensor(
    [1.0, 2.5, 4.0, 1.8], dtype=torch.float32, device=device
)
criterion = nn.CrossEntropyLoss(weight=class_weights)
~~~

Trọng số có thể khởi tạo từ inverse frequency hoặc effective number of samples, nhưng cần kiểm tra trên validation. Trọng số quá lớn có thể làm gradient nhiễu và precision giảm mạnh.

### 12.2. `pos_weight` cho multi-label

Trong BCEWithLogitsLoss, `pos_weight[k]` tăng đóng góp của positive examples cho nhãn \(k\). Một khởi tạo thường gặp:

\[
\operatorname{pos\_weight}_k
=\frac{N_k^-}{N_k^+},
\]

với \(N_k^+\) và \(N_k^-\) là số positive/negative đã xác minh trong train. Không tính unknown labels thành negative.

~~~python
pos_counts = torch.tensor([500, 80, 20], dtype=torch.float32)
neg_counts = torch.tensor([9500, 9920, 9980], dtype=torch.float32)
pos_weight = (neg_counts / pos_counts).to(device)
criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
~~~

`pos_weight` có thể giúp mô hình chú ý nhãn hiếm nhưng cũng làm xác suất đầu ra kém calibration hơn. Cần chọn threshold và đánh giá precision/recall theo từng nhãn.

Nếu \(N_k^+=0\), không thể tính tỷ lệ trên bằng phép chia thông thường và dữ liệu train chưa cung cấp ví dụ positive cho nhãn đó. Cần thu thập/kiểm tra thêm dữ liệu hoặc xác định chính sách cho nhãn chưa học được; không thay số 0 bằng một epsilon nhỏ rồi coi trọng số rất lớn là lời giải.

### 12.3. Sampling và augmentation

Có thể oversample mẫu hiếm, undersample mẫu phổ biến hoặc dùng augmentation văn bản (paraphrase, back-translation, synonym replacement). Cần thận trọng:

- Chỉ resample trong train, không thay đổi validation/test.
- Paraphrase có thể làm đổi nhãn, đặc biệt với phủ định, con số và thực thể.
- Oversampling bản sao y hệt có thể làm mô hình ghi nhớ.
- Với multi-label, oversampling một mẫu làm tăng đồng thời tất cả nhãn của mẫu đó; có thể vô tình làm lệch thêm nhãn đồng xuất hiện.

### 12.4. Focal loss

Focal loss giảm trọng số các mẫu dễ và tập trung hơn vào mẫu khó:

\[
\operatorname{FL}(p_t)=
-\alpha_t(1-p_t)^\gamma\log(p_t).
\]

Có thể dùng biến thể binary/multi-label khi nhiều negative dễ chiếm ưu thế. Focal loss thêm hyperparameter \(\alpha,\gamma\); không mặc định tốt hơn BCE. So sánh bằng ablation và validation.

## 13. Chọn threshold cho multi-label

Threshold mặc định 0.5 là điểm bắt đầu, không phải quy tắc tối ưu. Nếu nhãn hiếm hoặc chi phí false negative cao, threshold 0.5 có thể bỏ sót nhiều positive. Nếu threshold quá thấp, false positive tăng.

### 13.1. Threshold chung

Một threshold \(\tau\) áp cho mọi nhãn:

\[
\hat y_k=\mathbb 1[p_k\ge\tau].
\]

Ưu điểm là đơn giản, ít tham số và dễ vận hành. Nhược điểm là các nhãn có prevalence, calibration và chi phí lỗi khác nhau.

### 13.2. Threshold riêng theo nhãn

Chọn \(\tau_k\) riêng trên validation:

\[
\hat y_k=\mathbb 1[p_k\ge\tau_k].
\]

Có thể tối ưu F1, precision tại recall mục tiêu, recall tại precision mục tiêu hoặc expected cost theo từng nhãn. Nếu một nhãn có rất ít positive trong validation, threshold riêng dễ overfit; cần support tối thiểu, regularization hoặc threshold chung/nhóm nhãn.

### 13.3. Ví dụ chọn threshold theo F1

~~~python
import numpy as np
from sklearn.metrics import f1_score

def tune_per_label_thresholds(y_true, probabilities, candidates=None):
    # y_true, probabilities: [N, K]
    if candidates is None:
        candidates = np.linspace(0.05, 0.95, 19)

    num_labels = y_true.shape[1]
    thresholds = np.full(num_labels, 0.5, dtype=float)

    for k in range(num_labels):
        best_score = -1.0
        best_threshold = 0.5
        for threshold in candidates:
            pred = (probabilities[:, k] >= threshold).astype(int)
            score = f1_score(
                y_true[:, k], pred, zero_division=0
            )
            if score > best_score:
                best_score = score
                best_threshold = threshold
        thresholds[k] = best_threshold

    return thresholds
~~~

Đoạn mã giả định mọi phần tử `y_true` đều đã được xác minh là 0/1. Nếu có unknown labels, cần lọc/mask chúng khi tính F1 và khi tune threshold. Threshold phải được chọn bằng validation, sau đó khóa trước khi đánh giá test.

### 13.4. Top-K và giới hạn số nhãn

Một số hệ thống luôn cần trả đúng \(K'\) nhãn có điểm cao nhất, ví dụ gợi ý 3 chủ đề. Khi đó có thể dùng top-K thay threshold. Tuy nhiên, top-K luôn trả đủ số nhãn kể cả khi mọi xác suất đều thấp. Nếu số nhãn thực tế thay đổi, threshold thường phù hợp hơn; có thể kết hợp top-K với confidence floor.

## 14. Metric cho single-label classification

### 14.1. Confusion matrix

Với \(K\) lớp, confusion matrix \(C\) có:

\[
C_{i,j}=\#\{\text{mẫu có nhãn thật }i
\text{ và dự đoán }j\}.
\]

Đường chéo là dự đoán đúng; ngoài đường chéo là nhầm lẫn giữa các lớp. Xem confusion matrix theo class giúp phát hiện các nhóm nhãn gần nghĩa.

### 14.2. Precision, recall và F1

Với một lớp xem như positive:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

\[
F1=2\cdot
\frac{\operatorname{Precision}\cdot\operatorname{Recall}}
{\operatorname{Precision}+\operatorname{Recall}}.
\]

Precision trả lời trong các dự đoán dương có bao nhiêu đúng; recall trả lời trong các mẫu dương thực tế phát hiện được bao nhiêu.

### 14.3. Macro, micro và weighted average

- **Macro-F1:** tính F1 từng lớp rồi lấy trung bình đều; làm nổi bật lớp hiếm.
- **Micro-F1:** cộng TP/FP/FN qua các lớp rồi tính F1; lớp phổ biến ảnh hưởng nhiều hơn.
- **Weighted-F1:** trung bình F1 theo support từng lớp.

Nếu dữ liệu lệch lớp, báo accuracy một mình là chưa đủ. Nên báo macro-F1, per-class precision/recall và confusion matrix; có thể bổ sung micro/weighted theo mục tiêu.

## 15. Metric cho multi-label classification

Multi-label cần đánh giá ở cả cấp từng nhãn và cấp từng mẫu.

### 15.1. Per-label precision, recall, F1

Với mỗi nhãn \(k\), xem nó như bài toán nhị phân. Báo support positive, precision, recall và F1 riêng. Đây là cách phát hiện nhãn hiếm bị bỏ qua dù micro score tổng thể cao.

### 15.2. Micro-F1 và macro-F1

- **Micro-F1:** gộp TP/FP/FN của tất cả nhãn trước khi tính F1. Nhãn phổ biến có ảnh hưởng lớn.
- **Macro-F1:** tính F1 riêng từng nhãn rồi lấy trung bình không trọng số. Nhãn hiếm có ảnh hưởng ngang nhãn phổ biến.

### 15.3. Sample-F1

Tính F1 trên tập nhãn của từng văn bản, sau đó trung bình qua mẫu. Nó phản ánh chất lượng bộ nhãn được gán cho mỗi văn bản.

### 15.4. Hamming loss

Tỷ lệ quyết định nhãn sai trên toàn bộ cặp sample-label:

\[
\operatorname{HammingLoss}
=\frac{1}{NK}\sum_{i=1}^{N}\sum_{k=1}^{K}
\mathbb 1[\hat y_{i,k}\ne y_{i,k}].
\]

Thấp hơn là tốt hơn. Khi số nhãn rất lớn và phần lớn nhãn là negative, Hamming loss có thể trông tốt dù mô hình bỏ sót nhiều positive; cần xem cùng macro-F1/recall.

### 15.5. Subset accuracy / exact match

Một mẫu chỉ được tính đúng nếu **toàn bộ tập nhãn** dự đoán khớp chính xác tập nhãn thật. Metric này nghiêm ngặt và có thể thấp khi số nhãn mỗi mẫu lớn.

### 15.6. Ranking metrics

Nếu quan tâm thứ tự nhãn theo score, có thể dùng:

- Mean Average Precision (mAP) theo nhãn.
- Precision@K / Recall@K.
- Ranking loss hoặc coverage error.

Các metric ranking dùng score liên tục, không cần threshold cố định. Chúng hữu ích cho hệ thống gợi ý/tagging khi người dùng xem top nhãn.

### 15.7. Không so sánh metric khi quy ước positive khác nhau

Với multi-label, positive là “mẫu có nhãn \(k\)”. Khi báo AP/AUPRC, cần nêu cách xử lý nhãn không có positive trong test, cách trung bình qua nhãn và support. Với macro metric, phải ghi rõ nhãn không có positive được bỏ qua hay tính 0. Các thư viện có thể có quy ước khác nhau.

## 16. Calibration và quyết định theo chi phí lỗi

Một mô hình có thể có ranking tốt nhưng xác suất chưa calibration. Ví dụ, trong các dự đoán nhãn `refund` có score khoảng 0.8, chỉ 55% thực sự đúng. Nếu hệ thống dùng score để ước lượng rủi ro hoặc ưu tiên xử lý, cần kiểm tra calibration.

### 16.1. Reliability và Brier score

Với binary label:

\[
\operatorname{Brier}
=\frac{1}{N}\sum_{i=1}^{N}(p_i-y_i)^2.
\]

Brier thấp hơn thường tốt hơn; metric kết hợp cả discrimination và calibration, không phải calibration thuần túy.

Có thể chia dự đoán thành các bin theo confidence và so sánh confidence trung bình với tỷ lệ positive thực tế trong mỗi bin. Với multi-label, nên kiểm tra riêng từng nhãn hoặc nhóm nhãn có support đủ lớn.

### 16.2. Threshold theo chi phí

Giả sử false negative gây chi phí \(C_{FN}\), false positive gây chi phí \(C_{FP}\). Nếu xác suất đã calibration và chỉ có hai hành động, dự đoán positive khi:

\[
(1-p)C_{FP}<pC_{FN}.
\]

Tương đương:

\[
p>\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

Threshold tối ưu theo chi phí không nhất thiết là 0.5. Công thức này giả định chi phí cố định, quyết định độc lập và xác suất được calibration; trong vận hành cần đưa thêm chi phí review, giới hạn năng lực xử lý và hậu quả theo từng nhãn.

### 16.3. Abstention và human review

Có thể thêm vùng không chắc chắn:

- Score cao: tự động gán nhãn.
- Score thấp: không gán nhãn.
- Score ở giữa: chuyển người kiểm tra.

Với single-label, có thể abstain nếu max probability thấp hoặc margin giữa hai lớp đầu nhỏ. Với multi-label, có thể review những nhãn gần threshold hoặc những mẫu có tập nhãn bất thường. Cần báo coverage (tỷ lệ tự động xử lý), error rate trên phần tự động và workload chuyển người.

## 17. Ví dụ PyTorch: BiGRU classifier dùng chung cho hai kiểu nhãn

Ví dụ này nhận token IDs đã được tokenizer chuyển thành số nguyên. Mô hình dùng embedding, BiGRU và nối hidden state cuối của hai hướng. Cùng một encoder có thể trả \(K\) logits cho single-label hoặc multi-label; khác biệt nằm ở target và loss.

~~~python
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence

class TextBiGRUClassifier(nn.Module):
    def __init__(
        self,
        vocab_size,
        num_outputs,
        pad_id=0,
        embedding_dim=128,
        hidden_size=128,
        num_layers=1,
        dropout=0.2,
    ):
        super().__init__()
        self.embedding = nn.Embedding(
            vocab_size, embedding_dim, padding_idx=pad_id
        )
        self.encoder = nn.GRU(
            input_size=embedding_dim,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(2 * hidden_size, num_outputs)

    def forward(self, input_ids, lengths):
        # input_ids: [B, T], lengths: độ dài thật của từng chuỗi.
        embedded = self.embedding(input_ids)  # [B, T, E]
        lengths = torch.as_tensor(lengths, dtype=torch.long, device="cpu")
        packed = pack_padded_sequence(
            embedded,
            lengths,
            batch_first=True,
            enforce_sorted=False,
        )
        _, hidden = self.encoder(packed)  # [2*num_layers, B, H]
        forward_final = hidden[-2]       # [B, H], layer cuối, forward
        backward_final = hidden[-1]      # [B, H], layer cuối, backward
        representation = torch.cat(
            [forward_final, backward_final], dim=1
        )                                # [B, 2H]
        return self.classifier(self.dropout(representation))

model = TextBiGRUClassifier(
    vocab_size=20000,
    num_outputs=5,  # số class hoặc số nhãn
    pad_id=0,
)
input_ids = torch.randint(1, 20000, (8, 30))
lengths = torch.tensor([30, 28, 25, 21, 19, 17, 12, 8])
logits = model(input_ids, lengths)
print(logits.shape)  # [8, 5]
~~~

Trong ví dụ shape, `input_ids` đã được pad đúng theo `lengths`; dữ liệu thực phải bảo đảm các vị trí sau độ dài thật chứa PAD. Mô hình dùng BiGRU vì đây là phân loại văn bản offline: toàn bộ văn bản có sẵn trước khi dự đoán. Nếu ứng dụng cần phân loại prefix khi stream token, hãy cân nhắc GRU một chiều/causal.

## 18. Tạo batch có độ dài khác nhau

Một `collate_fn` có thể pad các chuỗi token ID và giữ lại lengths:

~~~python
import torch
from torch.nn.utils.rnn import pad_sequence

def collate_text_batch(batch, pad_id=0, multi_label=False):
    # Mỗi item: (token_ids_1d, target)
    sequences, targets = zip(*batch)
    lengths = torch.tensor(
        [len(sequence) for sequence in sequences],
        dtype=torch.long,
    )
    input_ids = pad_sequence(
        sequences,
        batch_first=True,
        padding_value=pad_id,
    )

    if multi_label:
        targets = torch.stack(targets).float()  # [B, K]
    else:
        targets = torch.tensor(targets, dtype=torch.long)  # [B]

    return input_ids, lengths, targets
~~~

Mỗi `token_ids_1d` cần là tensor `long` có ít nhất một token; nếu dataset cho phép văn bản rỗng, cần quy định token rỗng/special token thay thế để lengths dương khi dùng packed sequence. Với multi-label, mỗi target là vector float `[K]`; với single-label, target là scalar class index.

## 19. Vòng huấn luyện single-label

~~~python
import torch
import torch.nn as nn

def train_single_label_epoch(model, loader, optimizer, device):
    model.train()
    criterion = nn.CrossEntropyLoss()
    total_loss = 0.0
    total_examples = 0

    for input_ids, lengths, targets in loader:
        input_ids = input_ids.to(device)
        targets = targets.to(device)
        logits = model(input_ids, lengths)  # [B, K]
        loss = criterion(logits, targets)   # targets [B], long

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        batch_size = input_ids.size(0)
        total_loss += loss.item() * batch_size
        total_examples += batch_size

    return total_loss / max(total_examples, 1)
~~~

Gradient clipping có thể hữu ích cho RNN; `max_norm=1.0` chỉ là giá trị ví dụ cần tune. Trong thực nghiệm, tính validation loss/metric sau mỗi epoch và lưu checkpoint tốt nhất theo metric đã chọn, không chọn theo test.

## 20. Vòng huấn luyện multi-label

~~~python
import torch
import torch.nn as nn

def train_multi_label_epoch(
    model, loader, optimizer, device, pos_weight=None
):
    model.train()
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    total_loss = 0.0
    total_examples = 0

    for input_ids, lengths, targets in loader:
        input_ids = input_ids.to(device)
        targets = targets.to(device).float()  # [B, K]
        logits = model(input_ids, lengths)    # [B, K]
        loss = criterion(logits, targets)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        batch_size = input_ids.size(0)
        total_loss += loss.item() * batch_size
        total_examples += batch_size

    return total_loss / max(total_examples, 1)
~~~

`pos_weight` là tensor shape `[K]` trên cùng device với logits. Hàm trên giả định mọi nhãn trong target đã được xác minh là 0/1. Nếu có unknown labels, dùng masked loss ở phần tiếp theo; không thay unknown bằng 0.

## 21. Masked BCE khi annotation chưa đầy đủ

Nếu `known_mask[i,k]=1` khi nhãn \(k\) của mẫu \(i\) đã được xác minh, và 0 khi chưa biết, có thể chỉ tính loss ở vị trí đã biết:

~~~python
import torch
import torch.nn.functional as F

def masked_bce_with_logits(
    logits, targets, known_mask, pos_weight=None
):
    # logits/targets/known_mask đều có shape [B, K].
    element_loss = F.binary_cross_entropy_with_logits(
        logits,
        targets.float(),
        pos_weight=pos_weight,
        reduction="none",
    )
    weights = known_mask.to(
        device=element_loss.device, dtype=element_loss.dtype
    )
    return (element_loss * weights).sum() / weights.sum().clamp_min(1.0)
~~~

Ví dụ:

~~~python
targets = torch.tensor([
    [1., 0., 0.],
    [0., 1., 0.],
])
known_mask = torch.tensor([
    [1., 1., 0.],  # nhãn thứ ba chưa được xác minh
    [1., 1., 1.],
])
logits = torch.randn(2, 3)
loss = masked_bce_with_logits(logits, targets, known_mask)
~~~

Ở vị trí `known_mask=0`, loss không phạt dự đoán positive hay negative. Cần đảm bảo `targets` tại vị trí unknown có giá trị số hợp lệ (thường đặt 0 làm placeholder) vì BCE được tính trước khi nhân mask; placeholder không ảnh hưởng kết quả sau khi mask. Nếu một batch không có nhãn nào được xác minh, loss bằng 0 và batch đó không cung cấp gradient cho classifier.

## 22. Đánh giá mô hình và chọn threshold

### 22.1. Đánh giá single-label

~~~python
import torch
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)

@torch.inference_mode()
def predict_single_label(model, loader, device):
    model.eval()
    all_targets, all_predictions = [], []

    for input_ids, lengths, targets in loader:
        logits = model(input_ids.to(device), lengths)
        predictions = logits.argmax(dim=1).cpu()
        all_predictions.append(predictions)
        all_targets.append(targets.cpu())

    y_true = torch.cat(all_targets).numpy()
    y_pred = torch.cat(all_predictions).numpy()
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "report": classification_report(
            y_true, y_pred, zero_division=0
        ),
        "confusion_matrix": confusion_matrix(y_true, y_pred),
    }
~~~

`classification_report` cần `target_names` nếu muốn hiển thị tên lớp; phải truyền theo đúng thứ tự class ID mapping.

### 22.2. Đánh giá multi-label với threshold đã khóa

~~~python
import numpy as np
import torch
from sklearn.metrics import (
    f1_score,
    precision_score,
    recall_score,
    hamming_loss,
)

@torch.inference_mode()
def predict_multi_label(model, loader, device, thresholds):
    model.eval()
    all_targets, all_probabilities = [], []

    for input_ids, lengths, targets in loader:
        logits = model(input_ids.to(device), lengths)
        probabilities = torch.sigmoid(logits).cpu().numpy()
        all_probabilities.append(probabilities)
        all_targets.append(targets.cpu().numpy())

    y_true = np.concatenate(all_targets, axis=0)
    y_prob = np.concatenate(all_probabilities, axis=0)
    y_pred = (y_prob >= np.asarray(thresholds)[None, :]).astype(int)

    return {
        "micro_f1": f1_score(y_true, y_pred, average="micro", zero_division=0),
        "macro_f1": f1_score(y_true, y_pred, average="macro", zero_division=0),
        "samples_f1": f1_score(y_true, y_pred, average="samples", zero_division=0),
        "micro_precision": precision_score(y_true, y_pred, average="micro", zero_division=0),
        "micro_recall": recall_score(y_true, y_pred, average="micro", zero_division=0),
        "hamming_loss": hamming_loss(y_true, y_pred),
        "probabilities": y_prob,
        "predictions": y_pred,
    }
~~~

Hàm này giả định tất cả target đã được xác minh và threshold được chọn trước trên validation. Nếu có unknown labels, metric phải được tính trên known entries hoặc một tập test đã được gán nhãn đầy đủ; không dùng placeholder 0 như negative.

## 23. Báo cáo theo từng nhãn và threshold có known mask

Với multi-label, một con số macro/micro không đủ để chẩn đoán. Nên tạo bảng theo từng nhãn:

| Nhãn | Positive support | Precision | Recall | F1 | AP | Threshold |
|---|---:|---:|---:|---:|---:|---:|
| `billing` | Đo trên test | Đo | Đo | Đo | Đo | Chọn trên validation |
| `refund` | Đo trên test | Đo | Đo | Đo | Đo | Chọn trên validation |
| `technical` | Đo trên test | Đo | Đo | Đo | Đo | Chọn trên validation |

Một nhãn không có positive trong test không cung cấp thông tin recall; AP/F1 cho nhãn đó cần được xử lý theo quy tắc evaluator và báo rõ.

Nếu validation có unknown labels, có thể tune threshold trên phần đã xác minh:

~~~python
import numpy as np
from sklearn.metrics import f1_score

def tune_thresholds_with_known_mask(
    y_true, probabilities, known_mask, candidates=None
):
    # Cả ba mảng có shape [N, K].
    if candidates is None:
        candidates = np.linspace(0.05, 0.95, 19)

    num_labels = y_true.shape[1]
    thresholds = np.full(num_labels, 0.5, dtype=float)

    for k in range(num_labels):
        known = known_mask[:, k].astype(bool)
        if known.sum() == 0:
            continue  # Không có căn cứ để tune nhãn này.

        y_k = y_true[known, k]
        p_k = probabilities[known, k]
        if len(np.unique(y_k)) < 2:
            continue  # Chỉ có một phía: giữ threshold mặc định.

        scores = []
        for threshold in candidates:
            pred = (p_k >= threshold).astype(int)
            scores.append(f1_score(y_k, pred, zero_division=0))

        thresholds[k] = candidates[int(np.argmax(scores))]

    return thresholds
~~~

Nếu validation chỉ có một vài positive cho nhãn hiếm, threshold tối ưu có thể dao động mạnh. Có thể dùng threshold chung, shrink threshold riêng về threshold chung, chọn theo chi phí nghiệp vụ hoặc tích lũy thêm dữ liệu xác minh. Không nên tối ưu threshold trên test cuối.

## 24. Quan hệ giữa các nhãn

BCE sigmoid cơ bản xem từng nhãn như binary task và không mô hình hóa trực tiếp quan hệ giữa nhãn. Trong thực tế:

- `refund` có thể thường đi cùng `billing`.
- `login_error` có thể là nhãn con của `technical`.
- `urgent` có thể là thuộc tính độc lập với `delivery`.
- Một số cặp nhãn không thể cùng đúng theo quy tắc nghiệp vụ.

Các hướng mở rộng:

1. **Shared encoder + independent heads:** baseline đơn giản, dễ mở rộng.
2. **Classifier chains:** dự đoán nhãn theo chuỗi, nhãn trước có thể làm input cho nhãn sau; thứ tự nhãn ảnh hưởng kết quả.
3. **Label embeddings/graph:** học biểu diễn nhãn và quan hệ giữa chúng.
4. **Hierarchical classification:** dự đoán theo cây taxonomy, bảo đảm nhãn con phù hợp với nhãn cha.
5. **Constraint-based decoding:** sửa tập nhãn đầu ra theo các ràng buộc đã biết.

Không nên thêm label dependency chỉ vì nhãn có tương quan trong train. Tương quan có thể thay đổi theo domain; nếu ràng buộc là quy tắc nghiệp vụ cứng, cần biểu diễn và kiểm tra riêng. Baseline independent sigmoid vẫn là mốc so sánh hữu ích.

## 25. Phân tích lỗi và cải thiện dữ liệu

Sau khi đánh giá, lấy mẫu:

- False positives theo từng nhãn.
- False negatives theo từng nhãn.
- Mẫu có nhiều nhãn đồng thời.
- Mẫu không dự đoán nhãn nào.
- Mẫu có nhiều nhãn dự đoán nhưng chỉ một nhãn thật.
- Mẫu score gần threshold.
- Mẫu dài, nhiều ngôn ngữ, nhiều lỗi chính tả hoặc chứa thuật ngữ chuyên ngành.

Phân nhóm lỗi:

| Nhóm lỗi | Ví dụ | Hướng điều tra |
|---|---|---|
| Negation | “Không phải lỗi thanh toán” bị gán `payment_error` | Kiểm tra ngữ cảnh phủ định và annotation |
| Polysemy | Một từ có nhiều nghĩa | Contextual representation, thêm ví dụ |
| Label ambiguity | Hai nhãn gần nghĩa | Sửa guideline/taxonomy, adjudication |
| Long document | Tín hiệu ở cuối bị truncate | Chunking/hierarchical model |
| Rare label | Ít positive, recall thấp | Thu thập dữ liệu, class weighting, threshold |
| Domain shift | Cách viết mới hoặc từ chuyên ngành | Audit theo nguồn/thời gian, bổ sung dữ liệu |
| Annotation incompleteness | Positive chưa được gán | Known mask, xác minh lại nhãn |

Không phải lỗi nào cũng giải quyết bằng tăng model size. Nếu nhãn không nhất quán hoặc thiếu, mô hình lớn có thể học sự nhiễu đó mạnh hơn.

## 26. Lưu mô hình và triển khai inference

Một pipeline triển khai cần giữ đồng nhất:

1. Phiên bản tokenizer/vocabulary và special token IDs.
2. Quy tắc normalize văn bản và xử lý ngôn ngữ.
3. Maximum sequence length, truncation/chunking policy.
4. Model weights và kiến trúc.
5. Class mapping hoặc label order.
6. Threshold từng nhãn hoặc decision policy.
7. Phiên bản calibration (nếu có).

Nếu model được train với tokenizer A nhưng inference dùng tokenizer B, token IDs có thể mang ý nghĩa khác và dự đoán hỏng dù weights không thay đổi.

### 26.1. Lưu checkpoint

~~~python
import torch

checkpoint = {
    "model_state_dict": model.state_dict(),
    "vocab_size": vocab_size,
    "label_names": label_names,
    "pad_id": pad_id,
    "thresholds": thresholds,  # None với single-label nếu không dùng policy.
    "task_type": "multi_label",
    "max_length": max_length,
    "tokenizer_version": tokenizer_version,
}
torch.save(checkpoint, "text_classifier.pt")
~~~

Đây là cấu trúc minh họa; các biến metadata cần được tạo trong pipeline. Không lưu một danh sách label names khác thứ tự với output layer. Khi load, cần tái tạo đúng kiến trúc rồi nạp `state_dict`; chỉ lưu weights là chưa đủ để khôi phục tokenizer và decision policy.

### 26.2. Quyết định inference cho multi-label

~~~python
import torch

@torch.inference_mode()
def decode_multi_label(logits, thresholds, label_names):
    probabilities = torch.sigmoid(logits)
    threshold_tensor = torch.as_tensor(
        thresholds, dtype=probabilities.dtype, device=probabilities.device
    )
    selected = probabilities >= threshold_tensor

    decoded = []
    for row in selected:
        decoded.append([
            label_names[i]
            for i, is_selected in enumerate(row.tolist())
            if is_selected
        ])
    return decoded, probabilities
~~~

Nếu không nhãn nào vượt threshold, kết quả là danh sách rỗng; cần quyết định nghiệp vụ xem đó là “không có nhãn”, “ngoài taxonomy” hay cần human review. Không tự động gán nhãn phổ biến nhất nếu taxonomy không quy định.

## 27. Giám sát sau triển khai

Theo dõi theo thời gian:

- Tỷ lệ văn bản rỗng, quá dài, lỗi encoding và ngôn ngữ ngoài phạm vi.
- Phân bố token length, unknown-token rate và tỷ lệ truncation.
- Phân bố score theo nhãn và số nhãn được gán mỗi mẫu.
- Tỷ lệ không nhãn nào vượt threshold.
- Tỷ lệ human override và bất đồng với người dùng/nhân viên.
- Precision/recall/F1 theo nhãn khi ground truth đã được xác minh.
- Thay đổi theo nguồn, khách hàng, kênh và thời gian.

Score distribution drift không tự chứng minh performance giảm. Cần thu thập nhãn thực tế có kiểm soát và đánh giá theo nhóm. Khi taxonomy thay đổi, phải version label mapping và đánh giá lại model/threshold.

## 28. Thiết kế thực nghiệm so sánh mô hình

Một ablation hữu ích có thể bắt đầu từ:

| Cấu hình | Representation | Classifier | Mục đích |
|---|---|---|---|
| A | Word/char TF-IDF | Logistic Regression | Baseline tuyến tính |
| B | Pretrained static embeddings | Mean pooling + Linear | Kiểm tra embedding tĩnh |
| C | Trainable embeddings | BiGRU + Linear | Kiểm tra ngữ cảnh tuần tự |
| D | Pretrained Transformer encoder | CLS/mean pooling + Linear | Contextual baseline |
| E | Transformer fine-tuning | Task head | Thích nghi trực tiếp với tác vụ |

Giữ hoặc báo rõ:

1. Split, taxonomy, tokenizer và preprocessing.
2. Số mẫu, support từng nhãn và tỷ lệ unknown.
3. Model size, pretrained checkpoint và nguồn dữ liệu pretraining.
4. Optimizer, learning rate, batch size, số epoch/steps và seed.
5. Threshold policy và cách chọn threshold trên validation.
6. Metric micro/macro/per-label, ranking metrics nếu cần.
7. Latency, throughput, peak memory và chi phí inference.

Không chỉ so accuracy hoặc validation loss. Với multi-label mất cân bằng, macro-F1, per-label recall/AP và chi phí false positive/false negative có thể quan trọng hơn.

## 29. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng softmax cho multi-label | Ép các nhãn cạnh tranh, không thể đồng thời có xác suất cao độc lập | Sigmoid + BCEWithLogitsLoss |
| Dùng BCE cho single-label loại trừ nhau mà không có lý do | Có thể tạo nhiều/không nhãn | CrossEntropyLoss hoặc định nghĩa rõ binary formulation |
| Đưa softmax/sigmoid trước logits loss | Sai thang đầu vào, giảm ổn định số | Truyền logits thô |
| Target BCE là integer hoặc sai shape | Loss lỗi hoặc broadcasting ngoài ý muốn | Float `[B,K]` cùng shape logits |
| Xem unknown là negative | Phạt dự đoán đúng trên nhãn chưa gán | Lưu known mask hoặc xác minh nhãn |
| Chọn threshold trên test | Test bị dùng để tuning | Chọn trên validation rồi khóa |
| Chỉ báo micro-F1 | Nhãn hiếm bị che khuất | Báo macro và per-label support/metrics |
| Chỉ báo accuracy | Mô hình dự đoán lớp phổ biến có thể trông tốt | Báo precision/recall/F1 và confusion matrix |
| Oversample multi-label thiếu kiểm soát | Tăng đồng thời nhiều nhãn đồng xuất hiện | Theo dõi phân bố joint labels sau sampling |
| Augmentation đổi nghĩa | Tạo input/label mismatch | Audit paraphrase và bảo toàn phủ định/số/thực thể |
| Fit TF-IDF trên toàn dữ liệu | Leakage vocabulary/IDF | Fit trên train trong pipeline |
| Chia ngẫu nhiên bản sao cùng nguồn | Test bị rò rỉ nội dung | Group/time split và duplicate audit |
| Truncate mất phần chứa nhãn | False negative do input thiếu bằng chứng | Chunking/hierarchical encoding hoặc policy dài |
| Không lưu label order | Logit index ánh xạ sai tên nhãn | Version class/label mapping |
| Dùng threshold 0.5 cho mọi nhãn | Precision/recall không phù hợp prevalence/cost | Tune theo validation |
| Chọn threshold theo ít positive | Threshold dao động mạnh | Dùng support minimum, shrinkage hoặc threshold chung |
| Không kiểm tra calibration | Score bị hiểu sai như xác suất đáng tin | Reliability/Brier và calibration split |
| Chỉ xem aggregate metric | Không thấy nhóm lỗi/ngôn ngữ/nguồn cụ thể | Error analysis theo class, source và time |

## 30. Quy trình xây dựng text classifier

1. **Xác định quyết định:** mỗi văn bản có một lớp hay nhiều nhãn? Có được trả tập nhãn rỗng không?
2. **Chốt taxonomy:** định nghĩa lớp, quan hệ nhãn, background/unknown và guideline.
3. **Thu thập dữ liệu:** lưu văn bản, nhãn, nguồn, thời gian và trạng thái xác minh.
4. **Audit nhãn:** kiểm tra bất đồng, thiếu nhãn, nhãn hiếm và trường hợp ngoài phạm vi.
5. **Chia dữ liệu:** stratified/group/time split phù hợp; chống duplicate leakage.
6. **Tạo baseline:** TF-IDF + Logistic Regression hoặc Linear SVM.
7. **Chọn biểu diễn neural:** embedding, CNN/RNN hoặc Transformer theo context/compute.
8. **Chọn output/loss:** CE cho single-label; BCEWithLogits cho multi-label; masked loss nếu annotation chưa đầy đủ.
9. **Huấn luyện:** theo dõi loss, gradient, per-class validation metrics và checkpoint.
10. **Chọn threshold/policy:** dùng validation, support và chi phí lỗi; khóa policy trước test.
11. **Đánh giá test:** báo macro/micro/per-label, ranking/calibration và khoảng bất định khi cần.
12. **Phân tích lỗi:** FP/FN, phủ định, văn bản dài, nhãn hiếm, domain shift và annotation.
13. **Triển khai:** đóng gói tokenizer, model, label mapping, threshold và preprocessing.
14. **Giám sát:** theo dõi drift, human override và metric trên nhãn được xác minh.

## 31. Bài tập thực hành

### Bài A — Chọn single-label hay multi-label

Một hệ thống phân loại ticket có các nhãn `billing`, `refund`, `delivery`, `technical`. Ticket “Tôi bị trừ tiền hai lần và muốn hoàn lại” có thể đồng thời thuộc `billing` và `refund`.

1. Đây là single-label hay multi-label?
2. Target nên có dạng nào?
3. Nên dùng softmax hay sigmoid?
4. Nếu quy định mới bắt buộc mỗi ticket chỉ có một nhóm chính, bài toán thay đổi thế nào?

### Bài B — Tính loss

Một mẫu có hai nhãn, target \(y=[1,0]\), logits \(\ell=[\ln 3,0]\).

1. Tính sigmoid probability của mỗi nhãn.
2. Tính BCE trung bình trên hai nhãn (có thể giữ dạng log).
3. Vì sao softmax không phải lựa chọn phù hợp nếu hai nhãn có thể cùng đúng?

### Bài C — Mất cân bằng nhãn

Train set có 1.000 mẫu, một nhãn có 20 positive và 980 negative.

1. `pos_weight` theo tỷ lệ negative/positive là bao nhiêu?
2. Nêu một lợi ích và một rủi ro khi dùng trọng số này.
3. Metric nào nên xem ngoài micro-F1?

### Bài D — Chọn threshold

Validation có các dự đoán cho một nhãn:

| Mẫu | Xác suất | Nhãn thật |
|---|---:|---:|
| 1 | 0.90 | 1 |
| 2 | 0.70 | 1 |
| 3 | 0.60 | 0 |
| 4 | 0.40 | 1 |
| 5 | 0.20 | 0 |

1. Với threshold 0.5, tính TP, FP, FN, precision, recall và F1.
2. Với threshold 0.65, tính lại các chỉ số.
3. Threshold nào tốt hơn nếu tối ưu F1 trên chính validation này? Vì sao vẫn cần test độc lập?

### Bài E — Unknown labels

Một văn bản có target `[1,0,0]`, nhưng nhãn thứ ba chưa được người gán nhãn kiểm tra.

1. Vì sao không nên coi phần tử thứ ba là negative?
2. Viết known mask phù hợp.
3. Loss cần xử lý vị trí unknown thế nào?

### Bài F — Chọn metric

Một bộ dữ liệu multi-label có 10 nhãn, trong đó 2 nhãn chiếm 90% positive examples.

1. Vì sao micro-F1 có thể che khuất chất lượng 8 nhãn còn lại?
2. Macro-F1 và per-label recall bổ sung thông tin gì?
3. Khi nào cần báo precision@K hoặc mAP?

### Bài G — Thiết kế thực nghiệm

Nhóm muốn so TF-IDF + Logistic Regression, BiGRU và Transformer encoder cho multi-label support tagging.

Hãy nêu:

1. Các yếu tố cần kiểm soát khi chia dữ liệu và preprocessing.
2. Output/loss của từng mô hình.
3. Metric và threshold policy cần báo.
4. Các chỉ số vận hành cần đo.

## 32. Tự đối chiếu

**Bài A:** Đây là multi-label vì một ticket có thể đồng thời là `billing` và `refund`. Target là multi-hot `[B,4]` (ví dụ `[1,1,0,0]`), output 4 logits, sigmoid từng nhãn và BCEWithLogitsLoss. Nếu mỗi ticket chỉ có đúng một nhóm chính loại trừ nhau, chuyển sang single-label: class index `[B]`, softmax/argmax và CrossEntropyLoss.

**Bài B:** \(\sigma(\ln3)=3/4=0.75\), \(\sigma(0)=0.5\). BCE:

\[
\mathcal L=-\frac12\left[\log(0.75)+\log(1-0.5)\right]
=-\frac12\log(0.375)\approx0.4904.
\]

Softmax ép hai xác suất cộng thành 1 và làm các nhãn cạnh tranh, không phù hợp nếu chúng có thể cùng đúng.

**Bài C:** `pos_weight = 980/20 = 49`. Lợi ích: tăng trọng số lỗi bỏ sót positive hiếm; rủi ro: nhiều false positive hơn và calibration có thể xấu đi. Nên xem macro-F1, per-label precision/recall/AP và support.

**Bài D:** Với threshold 0.5, dự đoán positive ở mẫu 1, 2, 3: TP=2, FP=1, FN=1; precision \(=2/3\), recall \(=2/3\), F1 \(=2/3\). Với threshold 0.65, positive ở mẫu 1, 2: TP=2, FP=0, FN=1; precision=1, recall \(=2/3\), F1=0.8. Threshold 0.65 có F1 cao hơn trên validation này. Vẫn cần test độc lập vì threshold đã được chọn dựa trên validation và kết quả có thể không tổng quát.

**Bài E:** Nhãn chưa kiểm tra không đồng nghĩa không đúng; gán 0 sẽ tạo negative sai và phạt mô hình. Known mask là `[1,1,0]`. Loss BCE chỉ tính hai vị trí đã xác minh; vị trí thứ ba không đóng góp loss/gradient.

**Bài F:** Micro gộp mọi quyết định nên 2 nhãn phổ biến chi phối TP/FP/FN. Macro-F1 cho mỗi nhãn trọng số ngang nhau; per-label recall cho biết nhãn nào bị bỏ sót. Precision@K/mAP phù hợp khi hệ thống xếp hạng nhãn và người dùng xem top-K hoặc cần đánh giá ranking không phụ thuộc threshold.

**Bài G:** Chia group/time phù hợp, chống duplicate, fit TF-IDF/tokenizer trên train và giữ validation/test độc lập. Cả ba mô hình có output `[B,K]` logits và BCEWithLogitsLoss khi dùng multi-label; TF-IDF có One-vs-Rest Logistic Regression. Báo micro/macro/sample F1, per-label precision/recall/AP, Hamming loss, threshold từng nhãn và support. Đo latency p50/p95, throughput, peak memory, model size và cost/request; dùng cùng split, label mapping và validation threshold policy.

## 33. Ghi nhớ

- **Single-label** có đúng một lớp trong các lớp loại trừ nhau: class index, logits + CrossEntropyLoss, softmax/argmax.
- **Multi-label** có thể có nhiều nhãn cùng đúng: multi-hot target, logits + BCEWithLogitsLoss, sigmoid và threshold từng nhãn.
- Định nghĩa taxonomy và phân biệt **negative với unknown/unlabeled** trước khi huấn luyện; nhãn chưa xác minh không được mặc định là 0.
- TF-IDF là baseline quan trọng; embedding tĩnh, CNN/RNN và Transformer encoder có trade-off về ngữ cảnh, chi phí và dữ liệu.
- Chọn threshold trên validation theo F1, precision/recall mục tiêu hoặc chi phí nghiệp vụ; không mặc định 0.5 là tối ưu.
- Với dữ liệu lệch nhãn, báo **macro/micro/per-label metrics**, support và ranking metrics khi cần; accuracy hoặc micro-F1 riêng lẻ chưa đủ.
- Lưu tokenizer, preprocessing, label mapping, model, threshold và calibration cùng phiên bản.
- Chia dữ liệu theo nhóm/thời gian phù hợp, tránh duplicate leakage và đánh giá ở đúng cấp quyết định của sản phẩm.
- Giám sát score, phân bố nhãn, human override và performance khi có ground truth đã xác minh.

Thiết kế text classifier tốt bắt đầu từ việc xác định chính xác **mỗi văn bản được phép mang những nhãn nào và nhãn nào thực sự đã được xác minh**. Khi taxonomy, biểu diễn, loss, threshold và metric cùng phản ánh đúng bài toán, mô hình mới tạo ra quyết định có ích và có thể đánh giá được trong môi trường triển khai.
