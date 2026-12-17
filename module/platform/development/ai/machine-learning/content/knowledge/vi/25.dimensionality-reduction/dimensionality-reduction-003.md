# Truncated SVD cho ma trận thưa và biểu diễn văn bản

Dữ liệu văn bản thường được chuyển thành ma trận tài liệu–từ (document-term matrix). Mỗi hàng là một tài liệu, mỗi cột là một từ hoặc n-gram, còn giá trị trong ô biểu diễn số lần xuất hiện hoặc trọng số TF-IDF. Ma trận này có thể có hàng chục nghìn cột nhưng phần lớn ô bằng 0: mỗi tài liệu chỉ dùng một phần rất nhỏ từ vựng chung. Đây là **ma trận thưa (sparse matrix)**.

**Truncated Singular Value Decomposition (Truncated SVD)** tìm một biểu diễn hạng thấp của ma trận bằng cách giữ lại một số thành phần kỳ dị lớn nhất. Thay vì làm việc trực tiếp với hàng nghìn chiều từ vựng, ta có thể biểu diễn mỗi tài liệu bằng một vector ngắn hơn trong không gian tiềm ẩn. Với TF-IDF, cách kết hợp này thường được gọi là **Latent Semantic Analysis (LSA)**.

Trong module AI_MACHINE_LEARNING, Truncated SVD là một kỹ thuật xây dựng đặc trưng và giảm chiều cho dữ liệu thưa, đặc biệt hữu ích trước các bước phân loại, phân cụm, tìm kiếm tương tự và phân tích văn bản. Cần hiểu ma trận được phân rã như thế nào, vì sao không nên center dữ liệu thưa, cách diễn giải thành phần, cách chọn số chiều và cách tránh leakage trong quy trình đánh giá.

Sau bài học, người học có thể:

1. Mô tả cấu trúc ma trận tài liệu–từ và lý do nó thường rất thưa.
2. Giải thích SVD đầy đủ và xấp xỉ hạng thấp bằng Truncated SVD.
3. Phân biệt Truncated SVD với PCA trong cách xử lý phép trừ trung bình.
4. Kết hợp TF-IDF với Truncated SVD để tạo biểu diễn LSA cho tài liệu.
5. Đọc singular values, components và document embeddings.
6. Chọn số chiều bằng phổ singular values, explained variance, validation và mục tiêu downstream.
7. Dùng scikit-learn để giảm chiều, so sánh tài liệu bằng cosine similarity và tích hợp vào pipeline.
8. Nhận diện giới hạn về bộ nhớ, diễn giải, dữ liệu mới và rò rỉ dữ liệu.

## 1. Vì sao biểu diễn văn bản tạo ra ma trận thưa?

Giả sử ta có ba tài liệu:

- Tài liệu A: học máy, mô hình, dữ liệu.
- Tài liệu B: học sâu, mạng nơ-ron, mô hình.
- Tài liệu C: cơ sở dữ liệu, truy vấn, dữ liệu.

Nếu tạo từ vựng chung gồm các từ xuất hiện trong cả tập tài liệu, mỗi tài liệu chỉ dùng một vài từ trong toàn bộ từ vựng. Ma trận đếm có thể minh họa như sau:

| Tài liệu | học máy | mô hình | dữ liệu | mạng nơ-ron | truy vấn |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 1 | 1 | 1 | 0 | 0 |
| B | 0 | 1 | 0 | 1 | 0 |
| C | 0 | 0 | 1 | 0 | 1 |

Trong ví dụ nhỏ, một số ô đã bằng 0. Với tập tài liệu lớn và từ vựng hàng chục nghìn từ, tỷ lệ số 0 thường rất cao.

### 1.1. Document-term matrix

Gọi ma trận đầu vào là:

\[
X\in\mathbb{R}^{n\times p},
\]

trong đó:

- \(n\): số tài liệu.
- \(p\): số từ hoặc n-gram trong từ vựng.
- \(X_{ij}\): trọng số của từ j trong tài liệu i, chẳng hạn số lần xuất hiện hoặc TF-IDF.

Ma trận có thể có hàng nghìn hoặc hàng triệu hàng, nhiều cột, nhưng mỗi hàng chỉ có một số ít phần tử khác 0. Lưu dưới dạng dense sẽ tốn bộ nhớ cho cả các số 0; sparse matrix chỉ lưu vị trí và giá trị khác 0 cùng cấu trúc chỉ mục.

### 1.2. Count và TF-IDF

**Count Vectorization** ghi số lần từ xuất hiện. Tài liệu dài hoặc từ phổ biến có thể chi phối vector.

**TF-IDF** điều chỉnh tầm quan trọng của từ dựa trên tần suất trong tài liệu và mức độ phổ biến trong toàn bộ tập:

\[
TFIDF(t,d)=TF(t,d)\times IDF(t).
\]

Một dạng IDF thường dùng có làm trơn:

\[
IDF(t)=\log\left(\frac{1+n}{1+df(t)}\right)+1,
\]

trong đó \(df(t)\) là số tài liệu có chứa từ t và n là số tài liệu trong tập fit. Các thư viện có thể có quy ước TF/IDF và chuẩn hóa khác nhau; công thức trên là một cách minh họa phổ biến.

TF-IDF làm nổi bật từ có tính phân biệt hơn, nhưng ma trận vẫn thường rất thưa. Đây là đầu vào phù hợp để xem xét Truncated SVD.

### 1.3. Vì sao giảm chiều?

Giảm chiều có thể:

- Nén biểu diễn từ hàng nghìn chiều xuống vài chục hoặc vài trăm chiều.
- Giảm nhiễu do những từ ít hữu ích hoặc các biến thể từ vựng.
- Gom các mẫu đồng xuất hiện vào các hướng tiềm ẩn.
- Tạo vector dense có kích thước cố định cho phân cụm, tìm kiếm hoặc mô hình tiếp theo.
- Giảm chi phí lưu trữ và tính toán ở các bước downstream, nếu số chiều giảm đủ nhiều.

Giảm chiều cũng có thể làm mất thông tin. Mục tiêu không phải luôn giữ ít chiều nhất, mà là giữ đủ cấu trúc hữu ích cho nhiệm vụ.

## 2. Singular Value Decomposition

Với ma trận \(X\) có hạng r, SVD phân rã:

\[
X=U\Sigma V^T.
\]

Trong đó:

- \(U\): các vector kỳ dị trái, mô tả tọa độ của hàng trong hệ trục tiềm ẩn.
- \(\Sigma\): ma trận đường chéo chứa singular values không âm, thường được sắp giảm dần.
- \(V^T\): các vector kỳ dị phải, mô tả hướng trong không gian đặc trưng/cột.

Các cột của U và V trực giao chuẩn trong phân rã đầy đủ. Singular values cho biết mức độ quan trọng tương đối của từng hướng trong việc tái tạo ma trận theo chuẩn Frobenius.

### 2.1. SVD đầy đủ và kích thước ma trận

Với \(X\in\mathbb{R}^{n\times p}\), phân rã compact có thể viết:

\[
U\in\mathbb{R}^{n\times r},\quad
\Sigma\in\mathbb{R}^{r\times r},\quad
V^T\in\mathbb{R}^{r\times p},
\]

với \(r\le\min(n,p)\). SVD đầy đủ có thể chứa thêm các vector ứng với phần không gian còn lại; khi dữ liệu lớn, tính và lưu toàn bộ phân rã có thể tốn kém.

### 2.2. Singular values

Các singular values:

\[
\sigma_1\ge\sigma_2\ge\cdots\ge\sigma_r\ge0
\]

được sắp theo độ lớn giảm dần. Các hướng đầu thường nắm giữ phần lớn năng lượng tái tạo của ma trận; các hướng sau thường đóng góp ít hơn.

Nếu singular values lần lượt là 10, 4 và 2, tổng bình phương là:

\[
10^2+4^2+2^2=120.
\]

Giữ hai thành phần đầu giữ:

\[
\frac{10^2+4^2}{120}
=\frac{116}{120}\approx96{,}7\%
\]

năng lượng Frobenius của ví dụ. Đây là tỷ lệ năng lượng theo bình phương singular values, không nên nhầm với thuộc tính explained_variance_ratio_ của scikit-learn trong mọi ngữ cảnh.

## 3. Truncated SVD và xấp xỉ hạng thấp

Truncated SVD chỉ giữ k singular values lớn nhất và các vector tương ứng:

\[
X\approx X_k=U_k\Sigma_kV_k^T,
\qquad k\ll r.
\]

Ma trận \(X_k\) có hạng không vượt quá k. Trong số các xấp xỉ hạng k theo chuẩn Frobenius, phép cắt SVD tạo xấp xỉ có sai số nhỏ nhất về mặt toán học.

### 3.1. Chuyển tài liệu sang không gian tiềm ẩn

Khi mỗi hàng của X là một tài liệu và mỗi cột là một từ, ta có thể lấy tọa độ tài liệu trong không gian k chiều:

\[
Z=XV_k=U_k\Sigma_k,
\]

với:

\[
Z\in\mathbb{R}^{n\times k}.
\]

Thay vì vector từ vựng dài p chiều, mỗi tài liệu được biểu diễn bằng k giá trị. Hai tài liệu dùng từ khác nhau nhưng có cấu trúc đồng xuất hiện gần nhau có thể có vector tiềm ẩn gần nhau hơn so với biểu diễn từ vựng thô.

### 3.2. Kích thước các thành phần trong scikit-learn

Với TruncatedSVD:

- components_ có hình dạng \((k,p)\), mỗi hàng là một hướng trong không gian đặc trưng ban đầu.
- transform(X) tạo ma trận \((n,k)\).
- singular_values_ chứa k singular values được giữ.
- explained_variance_ratio_ mô tả tỷ lệ phương sai của dữ liệu được giải thích bởi từng thành phần theo cách tính của estimator.

Vì components_ tương ứng với \(V_k^T\), phép chiếu có dạng:

\[
Z=X\,components_^T.
\]

### 3.3. Vì sao gọi là truncated?

SVD đầy đủ có thể chứa rất nhiều thành phần. Truncated SVD giữ lại số chiều k được chọn và bỏ phần còn lại. Trong dữ liệu lớn, scikit-learn thường dùng thuật toán randomized SVD để ước lượng các hướng quan trọng mà không cần tính toàn bộ phân rã.

Thuật toán ngẫu nhiên có thể hiệu quả cho ma trận lớn, nhưng kết quả xấp xỉ phụ thuộc cấu hình và random_state. Tăng n_iter có thể cải thiện xấp xỉ trong một số trường hợp, đổi lại tăng thời gian tính toán.

## 4. Vì sao Truncated SVD phù hợp với ma trận thưa?

Một điểm khác biệt quan trọng giữa Truncated SVD và PCA là việc trừ trung bình.

### 4.1. PCA thường center dữ liệu

PCA cổ điển thực hiện trên ma trận đã trừ trung bình từng cột:

\[
X_c=X-\mathbf{1}\boldsymbol{\mu}^T.
\]

Nếu X là ma trận thưa, phần lớn ô bằng 0. Sau khi trừ mean, các ô 0 trở thành giá trị âm của mean cột, nên ma trận thường trở thành dense. Việc này có thể làm tăng mạnh bộ nhớ.

### 4.2. Truncated SVD không center đầu vào

TruncatedSVD phân rã ma trận đầu vào mà không trừ trung bình từng cột trước. Vì vậy, nó có thể làm việc trực tiếp với sparse matrix và giữ lợi ích lưu trữ thưa trong quá trình biểu diễn đầu vào.

Đây là lý do Truncated SVD thường được dùng cho TF-IDF và Latent Semantic Analysis.

### 4.3. Truncated SVD không phải PCA trên dữ liệu thưa

Hai kỹ thuật đều dựa trên phân rã kỳ dị và đều giảm chiều, nhưng mục tiêu và ma trận được phân rã khác nhau:

| Tiêu chí | PCA cổ điển | Truncated SVD |
| --- | --- | --- |
| Ma trận đầu vào cho phân rã | Dữ liệu đã center | Dữ liệu gốc, không center |
| Sparse matrix | Centering thường làm mất sparsity | Hỗ trợ sparse input |
| Vector chiếu | Principal directions của dữ liệu center | Hướng kỳ dị của ma trận gốc |
| Ứng dụng thường gặp | Dữ liệu số dense, phân tích phương sai | TF-IDF, count matrix, dữ liệu sparse |
| Diễn giải | Phương sai quanh mean | Cấu trúc hạng thấp của ma trận chưa center |

Với dữ liệu dense, đã center, PCA và SVD có quan hệ trực tiếp: PCA có thể được tính bằng SVD của ma trận đã center. Với ma trận văn bản thưa, Truncated SVD thường được áp dụng trực tiếp trên ma trận chưa center.

### 4.4. Phương sai giải thích và năng lượng SVD

Không nên đồng nhất hai khái niệm:

- Tỷ lệ năng lượng Frobenius giữ lại của xấp xỉ hạng thấp dựa trên tổng bình phương singular values.
- explained_variance_ratio_ của TruncatedSVD trong scikit-learn được tính từ phương sai của dữ liệu sau phép chiếu so với tổng phương sai đầu vào.

Vì đầu vào không được center như PCA, tổng explained_variance_ratio_ có thể nhỏ hơn 1. Không diễn giải nó như tỷ lệ tổng năng lượng SVD đã giữ nếu chưa xác định đúng định nghĩa đang dùng.

## 5. Latent Semantic Analysis cho văn bản

Khi áp dụng Truncated SVD lên ma trận TF-IDF, kỹ thuật thường được gọi là Latent Semantic Analysis (LSA). Ý tưởng là dùng các mẫu đồng xuất hiện từ trong tài liệu để tìm các hướng tiềm ẩn, có thể phản ánh chủ đề hoặc ngữ cảnh sử dụng từ.

### 5.1. Trực giác về ngữ nghĩa tiềm ẩn

Giả sử hai tài liệu không dùng nhiều từ giống nhau:

- Tài liệu A nói về neural network, training và model.
- Tài liệu B nói về deep learning, optimization và weights.

Từ vựng bề mặt có thể khác nhau, nhưng các từ có thể xuất hiện trong những ngữ cảnh tương tự ở nhiều tài liệu. LSA nén các mẫu đồng xuất hiện thành một số hướng chung; hai tài liệu có thể trở nên gần nhau trong không gian tiềm ẩn.

Đây là khả năng thống kê của biểu diễn, không phải hiểu ngôn ngữ như con người. LSA không tự hiểu ngữ cảnh theo thứ tự từ, phủ định, ngữ pháp hoặc ý định đầy đủ.

### 5.2. Diễn giải components

Mỗi hàng trong components_ chứa trọng số của các từ theo một thành phần. Có thể xem những từ có trọng số dương lớn và âm lớn để tìm các nhóm từ cùng đóng góp vào hướng đó.

Tuy nhiên:

- Dấu của một singular vector có thể đảo mà không làm thay đổi phân rã nếu đồng thời đảo dấu vector tương ứng ở phía kia.
- Vì vậy, dấu dương/âm của một thành phần không có ý nghĩa tuyệt đối.
- Thành phần không nhất thiết tương ứng một chủ đề đơn giản, tách biệt.
- Các từ có trọng số lớn giúp diễn giải hướng tiềm ẩn, nhưng không phải danh sách từ khóa được giám sát.

### 5.3. Từ vựng mới ở tài liệu mới

Vectorizer được fit trên tập train sẽ tạo một vocabulary cố định. Khi transform tài liệu mới, từ chưa có trong vocabulary bị bỏ qua. SVD cũng dùng các components đã học; không fit lại trên từng tài liệu mới.

Nếu tài liệu mới gần như chỉ có từ chưa từng thấy, vector TF-IDF có thể gần hoặc bằng vector 0. Khi đó embedding không mang nhiều thông tin; cần kiểm tra tỷ lệ token ngoài vocabulary và chất lượng dữ liệu đầu vào.

## 6. Chọn số chiều k

k điều khiển mức nén và lượng thông tin được giữ. k nhỏ giúp vector ngắn, nhanh và có thể giảm nhiễu, nhưng có nguy cơ gộp những khác biệt quan trọng. k lớn giữ nhiều chi tiết hơn, nhưng tăng bộ nhớ và có thể giữ cả nhiễu.

### 6.1. Xem singular values

Vẽ singular values theo thứ tự giảm dần. Nếu có điểm gãy (elbow), đó có thể là một gợi ý về số chiều mà sau đó mức đóng góp biên giảm. Tuy nhiên, elbow thường không rõ ràng và không phải quy tắc chọn k duy nhất.

### 6.2. Explained variance ratio

Có thể xem explained_variance_ratio_ và tổng tích lũy:

\[
R_k=\sum_{j=1}^{k}r_j,
\]

trong đó \(r_j\) là explained variance ratio của thành phần j theo estimator. Dùng nó như một chỉ báo mô tả, đồng thời nhớ rằng với TruncatedSVD không center, tổng tỷ lệ có thể nhỏ hơn 1.

### 6.3. Chọn k theo mục tiêu downstream

Nếu mục tiêu là phân loại văn bản, k tốt là k cho hiệu quả validation phù hợp với metric phân loại. Nếu mục tiêu là tìm kiếm, hãy đánh giá chất lượng retrieval. Nếu mục tiêu là phân cụm, kiểm tra độ ổn định và tính hữu ích của cụm.

Một cách thực tế là thử một tập giá trị k, chẳng hạn 50, 100, 200, 300 tùy kích thước vocabulary và dữ liệu, sau đó đánh giá trên cùng folds. Các con số này chỉ là điểm bắt đầu, không phải mặc định phổ quát.

### 6.4. Tái tạo ma trận và sai số

Từ embedding Z và components, có thể xấp xỉ ma trận:

\[
\hat X_k=ZV_k^T.
\]

Sai số tái tạo có thể đo bằng:

\[
\|X-\hat X_k\|_F.
\]

Sai số thường giảm khi tăng k. Nhưng tái tạo tốt hơn không đồng nghĩa hiệu quả downstream tốt hơn; một số chiều bổ sung có thể chủ yếu giữ chi tiết ít hữu ích cho nhiệm vụ.

### 6.5. Chi phí của k

Embedding dense có kích thước \(n\times k\). Nếu lưu float64, riêng phần giá trị cần xấp xỉ:

\[
8nk\text{ bytes}.
\]

Ví dụ, 1.000.000 tài liệu với 300 chiều cần khoảng 2,4 GB cho ma trận dense float64, chưa tính overhead, components, vectorizer và bản sao trung gian. Cần ước lượng bộ nhớ trước khi chọn k và quy mô dữ liệu.

## 7. Chuẩn bị văn bản trước khi phân rã

### 7.1. Tokenization và ngôn ngữ

Từ vựng phụ thuộc cách tách từ, chuẩn hóa Unicode, chữ hoa/chữ thường, dấu câu, stop words và n-gram. Với tiếng Anh, tokenization theo khoảng trắng và quy tắc từ của thư viện có thể là điểm bắt đầu. Với tiếng Việt, một từ có thể gồm nhiều âm tiết cách nhau bằng dấu cách; nếu coi mỗi âm tiết là token độc lập, các cụm từ như học máy hoặc xử lý ngôn ngữ tự nhiên có thể bị tách sai ý nghĩa. Có thể cần word segmentation hoặc tokenizer tiếng Việt phù hợp trước khi tạo TF-IDF.

Không nên dùng danh sách stop words tiếng Anh cho văn bản tiếng Việt. Tập stop words và quy tắc chuẩn hóa cần phù hợp ngôn ngữ và miền dữ liệu.

### 7.2. TF-IDF và n-gram

Unigram biểu diễn từng token riêng. Bigram hoặc n-gram dài hơn giữ được một phần thông tin cụm từ, ví dụ machine learning. Đổi lại, vocabulary lớn hơn và ma trận có thể thưa hơn.

Các tham số thường cần xem:

- min_df: bỏ token xuất hiện trong quá ít tài liệu.
- max_df: bỏ token quá phổ biến trong tập fit.
- ngram_range: chọn unigram, bigram hoặc các n-gram khác.
- max_features: giới hạn kích thước từ vựng.
- sublinear_tf: dùng biến đổi log cho term frequency.
- norm: chuẩn hóa vector TF-IDF theo hàng, thường là L2.

Các thống kê như IDF và vocabulary phải được học từ train trong quy trình đánh giá.

### 7.3. Chuẩn hóa vector tài liệu

TfidfVectorizer mặc định chuẩn hóa từng vector tài liệu theo L2. Điều này giúp giảm ảnh hưởng trực tiếp của độ dài tài liệu khi so sánh cosine similarity trong không gian TF-IDF.

Sau khi chiếu qua SVD, vector dense có thể được chuẩn hóa lại theo hàng bằng Normalizer trước khi dùng cosine similarity. Chuẩn hóa này là một quyết định cho tác vụ similarity; nếu downstream model cần độ lớn embedding, hãy đánh giá cả hai cách.

## 8. Thực hành Python: TF-IDF và Truncated SVD

Ví dụ dưới dùng một tập tài liệu nhỏ bằng tiếng Anh để minh họa pipeline. Với dữ liệu tiếng Việt, cần thay bước tokenization bằng bộ tách từ phù hợp trước khi dùng vectorizer.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install numpy pandas scipy scikit-learn
```

### 8.1. Chuẩn bị tài liệu train và test

```python
train_docs = [
    "machine learning models learn patterns from data",
    "supervised learning trains a model with labeled examples",
    "classification predicts categories from input features",
    "regression predicts continuous values from training data",
    "deep learning uses neural networks with many layers",
    "neural networks learn representations from examples",
    "database systems store records and support queries",
    "query optimization improves database performance",
    "relational databases organize data into tables",
    "data indexing helps retrieve records efficiently",
    "natural language processing analyzes text documents",
    "text classification assigns documents to categories",
    "information retrieval searches documents for relevant results",
    "search engines rank documents using text features",
    "language models learn patterns from large text collections",
    "document similarity compares text representations",
    "clustering groups similar documents without labels",
    "feature extraction converts raw text into numeric vectors",
    "sparse matrices store mostly zero values efficiently",
    "dimensionality reduction creates compact feature representations",
]

test_docs = [
    "neural models learn patterns for text classification",
    "database queries retrieve records from tables",
    "search systems compare document representations",
]
```

Tập test ở đây chỉ minh họa cách biến đổi tài liệu mới. Trong một bài toán thực, cần chọn cách chia phù hợp với mục tiêu triển khai và tránh tài liệu trùng hoặc cùng nguồn lọt qua hai partition.

### 8.2. Tạo ma trận TF-IDF thưa

```python
from sklearn.feature_extraction.text import TfidfVectorizer

vectorizer = TfidfVectorizer(
    lowercase=True,
    ngram_range=(1, 2),
    min_df=1,
    max_df=0.95,
    norm="l2",
)

X_train_tfidf = vectorizer.fit_transform(train_docs)
X_test_tfidf = vectorizer.transform(test_docs)

print("Train TF-IDF shape:", X_train_tfidf.shape)
print("Sparse format:", X_train_tfidf.getformat())
print("Non-zero entries:", X_train_tfidf.nnz)
print("Density:", X_train_tfidf.nnz / (
    X_train_tfidf.shape[0] * X_train_tfidf.shape[1]
))
```

fit_transform học vocabulary và IDF từ train, rồi tạo ma trận train. transform dùng đúng vocabulary và IDF đó cho test. Không gọi fit hoặc fit_transform trên test.

### 8.3. Fit Truncated SVD

```python
from sklearn.decomposition import TruncatedSVD

svd = TruncatedSVD(
    n_components=2,
    n_iter=10,
    random_state=42,
)

X_train_lsa = svd.fit_transform(X_train_tfidf)
X_test_lsa = svd.transform(X_test_tfidf)

print("Train embedding shape:", X_train_lsa.shape)
print("Test embedding shape:", X_test_lsa.shape)
print("Singular values:", svd.singular_values_)
print("Explained variance ratio:", svd.explained_variance_ratio_)
print("Cumulative ratio:", svd.explained_variance_ratio_.sum())
```

Kích thước embedding có hai cột vì k=2. Trong ứng dụng thật, cần chọn k dựa trên kích thước dữ liệu và kết quả validation; hai chiều ở ví dụ chỉ để minh họa.

### 8.4. Xem các từ đóng góp vào thành phần

```python
import numpy as np

terms = np.array(vectorizer.get_feature_names_out())

for component_id, component in enumerate(svd.components_):
    order = np.argsort(component)
    negative_terms = terms[order[:6]]
    positive_terms = terms[order[-6:][::-1]]

    print(f"Component {component_id}")
    print("Positive loadings:", positive_terms)
    print("Negative loadings:", negative_terms)
```

Thứ tự và dấu của các thành phần có thể đổi giữa các lần fit hoặc cách khởi tạo tương đương. Hãy diễn giải nhóm từ và quan hệ tương đối, không gán ý nghĩa tuyệt đối cho dấu dương/âm.

### 8.5. Chuẩn hóa embedding và tìm tài liệu tương tự

```python
from sklearn.preprocessing import Normalizer
from sklearn.metrics.pairwise import cosine_similarity

normalizer = Normalizer()
X_train_lsa_norm = normalizer.fit_transform(X_train_lsa)
X_test_lsa_norm = normalizer.transform(X_test_lsa)

similarity = cosine_similarity(
    X_test_lsa_norm,
    X_train_lsa_norm,
)

for test_index, row in enumerate(similarity):
    best_indices = np.argsort(row)[-3:][::-1]
    print(f"Query {test_index}: {test_docs[test_index]}")
    for train_index in best_indices:
        print(
            round(row[train_index], 3),
            train_docs[train_index],
        )
```

Cosine similarity càng gần 1 thì hướng hai vector càng giống nhau. Điểm similarity trong không gian LSA là độ tương đồng theo biểu diễn đã học, không phải xác suất hai tài liệu cùng chủ đề. Nếu vector embedding bằng 0, phép so sánh cosine không cung cấp thông tin hữu ích.

## 9. Tích hợp Truncated SVD vào mô hình downstream

Sau khi giảm chiều, embedding có thể được đưa vào Logistic Regression, Linear SVM, K-Means hoặc thuật toán khác tùy bài toán.

### 9.1. Pipeline cho phân loại văn bản

Khi có nhãn, hãy đặt vectorizer, SVD và classifier trong cùng Pipeline:

```python
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.linear_model import LogisticRegression

text_classifier = Pipeline([
    (
        "tfidf",
        TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=2,
            max_df=0.95,
        ),
    ),
    (
        "svd",
        TruncatedSVD(
            n_components=100,
            n_iter=7,
            random_state=42,
        ),
    ),
    (
        "classifier",
        LogisticRegression(max_iter=2000),
    ),
])
```

Giá trị 100 chỉ là ví dụ cho tập dữ liệu đủ lớn và vocabulary đủ rộng. Trong mỗi fold, số từ sau vectorization phải đủ để SVD tạo được số thành phần yêu cầu. Hãy chọn k phù hợp với kích thước của từng training fold.

### 9.2. Cross-validation không leakage

Đưa cả Pipeline vào cross-validation:

```python
from sklearn.model_selection import StratifiedKFold, cross_validate

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scores = cross_validate(
    text_classifier,
    documents,
    labels,
    cv=cv,
    scoring=["accuracy", "f1_macro"],
    return_train_score=True,
    n_jobs=-1,
)

print("CV accuracy:", scores["test_accuracy"].mean())
print("CV macro F1:", scores["test_f1_macro"].mean())
```

documents và labels là dữ liệu văn bản có nhãn của bài toán thực tế, cùng thứ tự hàng. Vì vectorizer và SVD ở trong Pipeline, mỗi fold chỉ học vocabulary, IDF và components từ phần train của fold; validation được transform bằng các bước đã fit đó.

Nếu fit TF-IDF hoặc SVD trên toàn bộ corpus trước khi cross-validation, cấu trúc từ vựng và hướng tiềm ẩn của validation đã ảnh hưởng vào biểu diễn. Dù SVD không dùng nhãn, đây vẫn là leakage từ phân phối validation vào quy trình đánh giá.

### 9.3. Chọn số chiều bằng GridSearchCV

Có thể tìm k cùng classifier:

```python
from sklearn.model_selection import GridSearchCV

search = GridSearchCV(
    estimator=text_classifier,
    param_grid={
        "svd__n_components": [50, 100, 200],
        "classifier__C": [0.1, 1.0, 10.0],
    },
    scoring="f1_macro",
    cv=cv,
    n_jobs=-1,
    return_train_score=True,
)

search.fit(documents_train, labels_train)

print("Best parameters:", search.best_params_)
print("Best CV macro F1:", search.best_score_)
```

Các giá trị k phải hợp lệ trong mọi training fold. Nếu vocabulary của một fold nhỏ hơn k yêu cầu, cấu hình sẽ lỗi; cần giới hạn lưới dựa trên dữ liệu và vectorizer. Sau khi chọn bằng CV, đánh giá một lần trên test độc lập.

## 10. Dùng embedding cho phân cụm và tìm kiếm

### 10.1. Phân cụm tài liệu

Embedding LSA có thể đưa vào K-Means hoặc thuật toán phân cụm khác. Trong không gian thấp chiều, khoảng cách có thể phản ánh mẫu đồng xuất hiện từ tốt hơn so với TF-IDF thô trong một số tập dữ liệu.

Tuy nhiên, lựa chọn số chiều và số cụm là hai quyết định khác nhau. k của SVD là số chiều tiềm ẩn; số cụm của K-Means là số nhóm mà thuật toán phân cụm tạo ra. Không đặt hai giá trị này bằng nhau theo mặc định.

### 10.2. Tìm kiếm tài liệu

Quy trình truy xuất có thể là:

1. Fit vectorizer trên corpus tài liệu đã chọn.
2. Fit Truncated SVD trên ma trận TF-IDF của corpus.
3. Transform toàn bộ tài liệu thành embedding.
4. Transform truy vấn bằng cùng vectorizer và SVD.
5. Chuẩn hóa vector nếu dùng cosine similarity.
6. Tìm các tài liệu có cosine similarity cao nhất.

Với corpus lớn, tính cosine similarity trực tiếp với mọi tài liệu có thể tốn thời gian. Có thể dùng approximate nearest neighbor index hoặc vector database, nhưng cần bảo đảm truy vấn và tài liệu được tạo embedding bằng cùng phiên bản vectorizer/SVD.

### 10.3. Cập nhật corpus

Khi thêm nhiều tài liệu mới, vocabulary và IDF có thể thay đổi. Nếu refit vectorizer và SVD, không gian tiềm ẩn mới có thể khác không gian cũ, kể cả thứ tự và dấu thành phần. Không trộn embedding cũ và mới trong cùng index mà không tái tạo nhất quán hoặc có chiến lược migration.

## 11. Kiểm tra chất lượng biểu diễn

Không nên chỉ nhìn explained variance hoặc hình scatter 2D. Hãy đánh giá theo mục tiêu:

| Mục tiêu | Cách kiểm tra |
| --- | --- |
| Nén dữ liệu | Kích thước embedding, bộ nhớ và sai số tái tạo trên mẫu kiểm tra |
| Phân loại | CV/test accuracy, macro F1, confusion matrix |
| Tìm kiếm | Precision@k, Recall@k, nDCG hoặc đánh giá thủ công trên truy vấn đại diện |
| Phân cụm | Độ ổn định, silhouette như chỉ báo bổ sung và khả năng diễn giải nhóm |
| Chủ đề tiềm ẩn | Nhóm từ có ý nghĩa, tài liệu đại diện và đánh giá của người hiểu miền |
| Vận hành | Thời gian fit/transform, latency truy vấn và kích thước lưu trữ |

### 11.1. Sai số tái tạo

Với một tập con nhỏ, có thể dùng inverse_transform để tái tạo xấp xỉ:

```python
X_test_approx = svd.inverse_transform(X_test_lsa)

reconstruction_error = np.linalg.norm(
    X_test_tfidf.toarray() - X_test_approx,
    ord="fro",
)

print("Sample reconstruction error:", reconstruction_error)
```

Ví dụ trên chỉ phù hợp với ma trận test nhỏ vì toarray tạo bản dense. Với ma trận lớn, không chuyển toàn bộ sparse matrix sang dense chỉ để tính sai số; hãy lấy một tập con hoặc dùng cách tính sparse-aware.

### 11.2. Độ ổn định của components

Do SVD có thể có dấu thành phần đảo, so sánh trực tiếp từng vector components giữa hai lần fit có thể gây hiểu nhầm. Nếu cần kiểm tra ổn định, hãy xét tương đồng giữa các không gian con hoặc đối chiếu tài liệu lân cận và kết quả downstream sau khi căn chỉnh dấu/thứ tự phù hợp.

### 11.3. Không diễn giải LSA như topic model xác suất

LSA tạo các trục tuyến tính có trọng số từ dương và âm. Nó không tạo phân phối xác suất chủ đề cho từng tài liệu như một topic model xác suất. Một tài liệu có thể có tọa độ âm trên một thành phần; điều đó không có nghĩa tài liệu có xác suất âm thuộc chủ đề.

## 12. Hiệu năng và bộ nhớ

### 12.1. Sparse input, dense output

TfidfVectorizer thường trả sparse matrix. TruncatedSVD có thể xử lý sparse input, nhưng ma trận sau transform thường là dense vì mỗi tài liệu có tọa độ trên tất cả k thành phần.

Điều này có nghĩa giảm chiều không tự động làm toàn bộ pipeline tiết kiệm bộ nhớ. Hãy tính kích thước \(n\times k\), số bản sao trung gian và bộ nhớ khi lưu index.

### 12.2. Chọn định dạng sparse

CSR thường phù hợp cho các phép toán theo hàng và được dùng phổ biến trong pipeline văn bản. Một số thuật toán có thể tối ưu cho CSR/CSC khác nhau; nên giữ định dạng đầu ra của vectorizer nếu tương thích và tránh chuyển đổi lặp đi lặp lại.

### 12.3. Randomized SVD

Thuật toán randomized SVD xấp xỉ không gian con ứng với các singular values lớn. Các tham số như n_components, n_iter và random_state ảnh hưởng đến số chiều, chất lượng xấp xỉ và khả năng tái lập.

Tăng n_iter có thể hữu ích khi phổ singular values giảm chậm hoặc các thành phần khó tách biệt. Nhưng không nên tăng vô hạn; hãy đo thời gian và kiểm tra chất lượng trên tập dữ liệu đại diện.

### 12.4. Khi nào không nên giảm chiều?

- Vocabulary vốn đã nhỏ và mô hình downstream xử lý sparse matrix hiệu quả.
- Cần giải thích trực tiếp từng từ trong mô hình.
- Việc giảm chiều làm mất các từ hiếm nhưng có ý nghĩa dự đoán cao.
- Corpus thay đổi liên tục và chi phí tái fit/re-index quá lớn.
- Mục tiêu cần mô hình hóa ngữ cảnh sâu hoặc thứ tự từ mà LSA không biểu diễn.

Truncated SVD là một lựa chọn hữu ích, không phải bước bắt buộc cho mọi bài toán văn bản.

## 13. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chuyển TF-IDF sang dense trước SVD | Tốn bộ nhớ lớn | Giữ sparse matrix và dùng TruncatedSVD |
| Center sparse matrix trước SVD | Ma trận thường trở nên dense | Dùng TruncatedSVD trực tiếp trên sparse input |
| Coi Truncated SVD giống PCA hoàn toàn | Diễn giải sai phép biến đổi | Phân biệt dữ liệu center và chưa center |
| Chọn k chỉ theo explained variance | Có thể giữ chiều ít hữu ích cho nhiệm vụ | Đánh giá downstream trên validation |
| Coi components là chủ đề có xác suất | Diễn giải quá mức | Xem components là hướng tuyến tính và kiểm tra từ/tài liệu đại diện |
| Fit vectorizer/SVD trước khi chia CV | Validation ảnh hưởng vocabulary, IDF và latent space | Đặt mọi bước trong Pipeline |
| Fit lại vectorizer cho query | Không gian từ vựng khác corpus | Dùng đúng vectorizer đã fit để transform |
| Trộn embedding từ hai lần fit khác nhau | Không gian tọa độ không còn nhất quán | Version hóa vectorizer/SVD và tái tạo index |
| Quên dense output sau SVD | Ước lượng thiếu bộ nhớ | Tính trước \(n\times k\) và dtype |
| Dùng stop words sai ngôn ngữ | Loại nhầm hoặc giữ quá nhiều token | Dùng tokenizer/stop list theo ngôn ngữ |
| Cho rằng dấu âm của component có nghĩa phủ định | Hiểu sai do dấu vector có thể đảo | Diễn giải quan hệ tải trọng, không gán nghĩa tuyệt đối cho dấu |
| Đánh giá bằng reconstruction error duy nhất | Bỏ qua mục tiêu downstream | Dùng metric phù hợp tác vụ |
| Dùng LSA như topic model xác suất | Gán sai ý nghĩa tọa độ | Phân biệt biểu diễn tuyến tính với phân phối chủ đề |

## 14. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Kích thước ma trận

Một corpus có 12.000 tài liệu và vocabulary 30.000 từ. Mỗi tài liệu chỉ chứa trung bình 120 từ khác nhau.

1. Ma trận TF-IDF có bao nhiêu hàng và cột?
2. Xấp xỉ số phần tử khác 0 nếu mỗi tài liệu có đúng 120 token khác nhau sau vectorization?
3. Vì sao sparse matrix phù hợp hơn dense matrix?

### Bài tập 2 — Xấp xỉ hạng thấp

Một ma trận có singular values 10, 4 và 2.

1. Tổng bình phương singular values là bao nhiêu?
2. Nếu giữ hai thành phần đầu, tỷ lệ năng lượng Frobenius được giữ là bao nhiêu?
3. Vì sao tỷ lệ này không nên tự động được gọi là explained_variance_ratio_ của TruncatedSVD trong mọi ngữ cảnh?

### Bài tập 3 — PCA hay Truncated SVD?

Một document-term matrix có 100.000 cột và phần lớn giá trị bằng 0.

1. Vì sao center ma trận có thể làm mất lợi ích sparse?
2. Truncated SVD xử lý điểm này như thế nào?
3. Sự khác biệt này ảnh hưởng ra sao đến lựa chọn kỹ thuật?

### Bài tập 4 — Đọc biểu diễn xác suất?

Một tài liệu có embedding LSA là \((0{,}7,-0{,}2,0{,}4)\).

1. Vì sao giá trị âm không phải xác suất âm?
2. Vì sao không thể nói tài liệu có 70% xác suất thuộc thành phần thứ nhất?
3. Cần dùng loại mô hình nào nếu mục tiêu thật sự là phân phối xác suất chủ đề?

### Bài tập 5 — Tránh leakage

Một nhóm fit TfidfVectorizer và TruncatedSVD trên toàn bộ corpus, sau đó mới chia train/test để đánh giá Logistic Regression.

1. Những thông tin nào của test đã ảnh hưởng biểu diễn?
2. Hãy mô tả cách tổ chức Pipeline đúng.
3. Vì sao SVD không dùng nhãn vẫn có thể gây leakage?

### Bài tập 6 — Chọn số chiều

Hai cấu hình cho kết quả:

| Số chiều k | CV macro F1 | Bộ nhớ embedding |
| ---: | ---: | ---: |
| 50 | 0,81 | 0,4 GB |
| 200 | 0,82 | 1,6 GB |

1. Cấu hình nào có macro F1 cao hơn?
2. Mức cải thiện có lớn so với chi phí bộ nhớ tăng không?
3. Cần xem thêm gì trước khi triển khai?

### Gợi ý tự đối chiếu

**Bài 1:** Ma trận có 12.000 hàng và 30.000 cột. Số phần tử khác 0 xấp xỉ \(12.000\times120=1.440.000\). Dense có \(360.000.000\) ô, phần lớn bằng 0; sparse chỉ lưu các phần tử khác 0 và chỉ mục nên tiết kiệm bộ nhớ.

**Bài 2:** Tổng bình phương là \(100+16+4=120\). Hai thành phần đầu giữ \((100+16)/120=116/120\approx96,7\%\) năng lượng Frobenius. explained_variance_ratio_ của scikit-learn dựa trên phương sai dữ liệu được chiếu, trong khi tỷ lệ trên dùng tổng bình phương singular values của ma trận chưa center.

**Bài 3:** Trừ mean làm các ô 0 trở thành giá trị âm của mean cột, khiến ma trận thường dense. Truncated SVD không center và hỗ trợ sparse input. Vì vậy, với document-term matrix thưa, Truncated SVD thường là lựa chọn phù hợp hơn PCA cổ điển.

**Bài 4:** Embedding là tọa độ trong không gian tuyến tính, không phải vector xác suất; tọa độ có thể âm hoặc dương. Giá trị 0,7 không có nghĩa xác suất 70%. Nếu cần phân phối chủ đề xác suất, có thể xem xét topic model xác suất như LDA với giả định phù hợp.

**Bài 5:** Test đã ảnh hưởng vocabulary, document frequency/IDF và các hướng SVD. Đặt TfidfVectorizer, TruncatedSVD và LogisticRegression trong cùng Pipeline rồi đưa Pipeline vào cross-validation. SVD không dùng nhãn nhưng vẫn học cấu trúc phân phối từ cả validation/test nếu fit trước khi chia.

**Bài 6:** k=200 có macro F1 cao hơn 0,01 nhưng bộ nhớ gấp bốn lần. Cần xem độ lệch chuẩn qua folds, test độc lập, latency, chi phí lưu trữ, độ ổn định và giá trị nghiệp vụ của mức cải thiện trước khi chọn.

## 15. Ghi nhớ

Truncated SVD giúp chuyển ma trận thưa nhiều chiều thành biểu diễn dense ít chiều:

1. **Document-term matrix:** hàng là tài liệu, cột là từ/n-gram, phần lớn ô bằng 0.
2. **SVD:** phân rã ma trận thành U, singular values và V.
3. **Truncated SVD:** giữ k hướng kỳ dị lớn nhất để tạo xấp xỉ hạng thấp.
4. **LSA:** dùng phép chiếu TF-IDF sang không gian tiềm ẩn để biểu diễn tài liệu.
5. **Không center:** giữ đầu vào sparse, tránh làm các ô 0 thành giá trị khác 0.
6. **Chọn k:** kết hợp singular values, explained variance, metric downstream, bộ nhớ và độ ổn định.
7. **Pipeline:** fit vectorizer và SVD chỉ trên train trong mỗi fold, rồi transform validation/test.
8. **Diễn giải:** components là hướng tuyến tính, không phải xác suất chủ đề; embedding mới phải dùng cùng không gian đã fit.

Truncated SVD đặc biệt hữu ích khi cần nén TF-IDF hoặc ma trận thưa để xây dựng đặc trưng cho phân loại, phân cụm và tìm kiếm văn bản. Chất lượng cuối cùng phụ thuộc vào tokenization, weighting, số chiều, cách chia dữ liệu và mục tiêu downstream; hãy đánh giá toàn bộ quy trình trên dữ liệu chưa dùng để fit.
