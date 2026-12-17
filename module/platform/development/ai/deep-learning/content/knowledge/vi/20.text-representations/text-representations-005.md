# Word2Vec, GloVe và giới hạn của embedding tĩnh

Trong module **AI_DEEP_LEARNING**, mô hình học sâu xử lý ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị bằng cách học biểu diễn phù hợp với dữ liệu. Với văn bản, máy tính cần chuyển token thành vector số để các tầng neural network có thể tính toán. **Word2Vec** và **GloVe** là hai phương pháp kinh điển học word embedding: mỗi từ trong từ vựng được gắn với một vector có số chiều cố định, sao cho quan hệ thống kê giữa từ và ngữ cảnh được phản ánh phần nào trong hình học của không gian vector.

Word2Vec học vector thông qua nhiệm vụ dự đoán từ trong ngữ cảnh, với hai kiến trúc chính là CBOW và Skip-gram. GloVe học vector bằng cách phân tích thống kê đồng xuất hiện từ trên toàn corpus và tối ưu một hàm mục tiêu có trọng số. Cả hai tạo ra **embedding tĩnh**: một từ có cùng vector bất kể nó xuất hiện trong câu nào. Đặc điểm này giúp biểu diễn gọn, tra cứu nhanh và dễ tái sử dụng, nhưng cũng gây hạn chế với từ đa nghĩa, ngữ cảnh, từ ngoài từ vựng và cấu trúc câu.

Bài học thuộc chương **Biểu diễn văn bản** trình bày giả thuyết phân bố, mục tiêu CBOW/Skip-gram, negative sampling, hierarchical softmax, hàm mục tiêu GloVe, cách huấn luyện và đánh giá embedding, cùng những giới hạn của vector tĩnh. Các ví dụ PyTorch và Gensim giúp người học hiểu quy trình xây dựng từ vựng, tạo cặp ngữ cảnh, học vector và sử dụng embedding trong tác vụ downstream.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích word embedding và giả thuyết phân bố trong biểu diễn ngôn ngữ.
2. Phân biệt one-hot representation với dense word embedding.
3. Mô tả CBOW và Skip-gram, xác định đầu vào, mục tiêu dự đoán và cách tạo training pairs.
4. Viết objective của Skip-gram softmax và giải thích vì sao full softmax tốn kém với từ vựng lớn.
5. Giải thích negative sampling, noise distribution và vai trò của số lượng negative samples.
6. Mô tả hierarchical softmax ở mức cây mã hóa.
7. Viết hàm mục tiêu GloVe và giải thích ma trận co-occurrence, weighting function cùng word/context vectors.
8. So sánh Word2Vec và GloVe về tín hiệu học, mục tiêu, chi phí và cách xây dựng corpus.
9. Diễn giải cosine similarity, vector analogy và giới hạn của các phép tính hình học.
10. Nhận diện vấn đề của embedding tĩnh: đa nghĩa, ngữ cảnh, OOV, domain shift, bias và compositionality.
11. Phân biệt intrinsic evaluation với extrinsic evaluation.
12. Dùng PyTorch/Gensim để huấn luyện, trích xuất, kiểm tra và lưu embedding.
13. Thiết kế thí nghiệm so sánh embedding theo dữ liệu, kích thước vector và tác vụ thực tế.

## 2. Từ token đến vector

Neural network không xử lý trực tiếp chuỗi ký tự như con người đọc. Trước tiên, văn bản được chuẩn hóa và tách thành đơn vị (token), sau đó mỗi token được ánh xạ sang biểu diễn số.

Giả sử từ vựng có `V` từ. One-hot encoding biểu diễn từ thứ i bằng vector:

\[
x_i\in\{0,1\}^{V},
\]

trong đó chỉ phần tử i bằng 1, các phần tử còn lại bằng 0. Hai từ khác nhau có vector trực giao, nên one-hot không thể hiện rằng hai từ có nghĩa gần nhau.

Word embedding ánh xạ token vào vector d chiều:

\[
E:\mathcal V\rightarrow\mathbb R^d,
\qquad
w_i\mapsto v_i.
\]

Thông thường `d\ll V`. Ma trận embedding có shape `V\times d`; tra cứu token tương đương lấy một hàng của ma trận.

### 2.1. Ví dụ trực giác

Trong một corpus, các từ “bác sĩ”, “bệnh viện”, “bệnh nhân” có thể xuất hiện trong những ngữ cảnh tương tự. Các từ “bóng đá”, “cầu thủ”, “sân vận động” thường có nhóm ngữ cảnh khác. Nếu mô hình học tốt, vector của những từ có phân bố ngữ cảnh gần nhau có thể nằm gần nhau hơn trong không gian embedding.

Đây là quan hệ thống kê, không phải định nghĩa từ điển. Hai từ có thể thường xuất hiện cùng nhau nhưng không đồng nghĩa, chẳng hạn “bác sĩ” và “bệnh viện”. Embedding phản ánh các mẫu sử dụng trong corpus và mục tiêu huấn luyện.

### 2.2. Embedding matrix là tham số học được

Một embedding layer có thể xem là bảng tra cứu:

\[
\operatorname{Embedding}(i)=E[i].
\]

Các vector ban đầu thường được khởi tạo ngẫu nhiên hoặc lấy từ pretrained embeddings. Trong huấn luyện, gradient cập nhật các hàng được sử dụng trong batch. Vì thế, embedding học được phụ thuộc corpus, tokenizer, objective, chiều vector, tần suất từ và quy trình tối ưu.

## 3. Giả thuyết phân bố

Giả thuyết phân bố (distributional hypothesis) thường được tóm tắt bằng ý tưởng: **từ xuất hiện trong những ngữ cảnh tương tự thường có ý nghĩa hoặc chức năng ngôn ngữ gần nhau**.

Word2Vec và GloVe khai thác quan hệ giữa từ và ngữ cảnh theo hai cách khác nhau:

- Word2Vec tạo các nhiệm vụ dự đoán cục bộ từ những cửa sổ quanh token.
- GloVe tổng hợp thống kê đồng xuất hiện trên corpus rồi học vector giải thích các thống kê đó.

### 3.1. Context window

Với câu token hóa:

`["mô_hình", "học", "biểu_diễn", "từ", "dữ_liệu"]`

nếu chọn token trung tâm là “biểu_diễn” và cửa sổ bán kính 2, các context tokens là “mô_hình”, “học”, “từ”, “dữ_liệu”.

Kích thước cửa sổ ảnh hưởng loại quan hệ được học:

- Cửa sổ nhỏ thường nhấn mạnh quan hệ cú pháp hoặc kết hợp gần.
- Cửa sổ lớn có thể thu thập quan hệ chủ đề/ngữ nghĩa rộng hơn.
- Cửa sổ quá lớn có thể đưa vào nhiều từ ít liên quan trực tiếp.

Một số implementation dùng dynamic window: bán kính thực tế được lấy ngẫu nhiên trong khoảng từ 1 đến window tối đa. Cách này làm các khoảng cách gần xuất hiện thường xuyên hơn trong training pairs.

### 3.2. Co-occurrence không đồng nghĩa với đồng nghĩa

Hai từ có thể có vector gần nhau vì:

- Chúng thay thế nhau trong cùng vị trí cú pháp.
- Chúng thường cùng xuất hiện trong một chủ đề.
- Một từ là đối tượng và từ kia là thuộc tính/công cụ liên quan.
- Chúng xuất hiện trong những tài liệu hoặc miền dữ liệu giống nhau.

Do đó, cosine similarity cao không chứng minh hai từ là từ đồng nghĩa. Cần xem corpus và tác vụ đang dùng embedding.

## 4. Word2Vec: học vector bằng dự đoán ngữ cảnh

Word2Vec là họ phương pháp học embedding thông qua một nhiệm vụ dự đoán đơn giản. Mạng có một lớp embedding đầu vào và một lớp embedding đầu ra. Trong quá trình huấn luyện, vector được điều chỉnh sao cho từ trung tâm và từ ngữ cảnh có quan hệ dự đoán phù hợp với dữ liệu.

Hai kiến trúc chính:

- **CBOW (Continuous Bag of Words):** dùng các từ ngữ cảnh để dự đoán từ trung tâm.
- **Skip-gram:** dùng từ trung tâm để dự đoán các từ ngữ cảnh xung quanh.

Cả hai có thể dùng softmax, negative sampling hoặc hierarchical softmax tùy thiết kế/implementation.

### 4.1. Hai ma trận embedding

Word2Vec thường duy trì hai ma trận:

\[
W\in\mathbb R^{V\times d},
\qquad
W'\in\mathbb R^{V\times d}.
\]

- Hàng của W là input/center embeddings.
- Hàng của W' là output/context embeddings.

Với token trung tâm c và token ngữ cảnh o, score đơn giản là tích vô hướng:

\[
s(c,o)=v_c^\top v'_o.
\]

Score cao có nghĩa c và o phù hợp hơn theo objective dự đoán. Sau huấn luyện, người dùng thường trích input vectors, output vectors hoặc kết hợp hai ma trận; lựa chọn nào tốt hơn phụ thuộc corpus và tác vụ downstream.

## 5. CBOW: dự đoán từ trung tâm từ ngữ cảnh

CBOW lấy các từ xung quanh làm đầu vào và dự đoán token trung tâm.

Ví dụ với câu:

`["mạng", "nơ-ron", "học", "đặc_trưng", "từ", "ảnh"]`

nếu từ trung tâm là “đặc_trưng”, một context window có thể cung cấp “học”, “từ” và các từ lân cận khác làm đầu vào. Mô hình tổng hợp embedding context, sau đó dự đoán từ trung tâm.

### 5.1. Biểu diễn context

Giả sử context gồm C token với embedding `v_{c_1},\ldots,v_{c_C}`. CBOW có thể lấy trung bình:

\[
h=\frac1C\sum_{j=1}^{C}v_{c_j}.
\]

Sau đó tính xác suất từ trung tâm w:

\[
P(w\mid context)=
\frac{\exp(v'_w{}^\top h)}
{\sum_{j=1}^{V}\exp(v'_j{}^\top h)}.
\]

Đây là dạng full softmax minh họa. Một số implementation có cách tổng hợp hoặc tối ưu khác, nhưng nguyên lý là context representation dự đoán từ trung tâm.

### 5.2. Ưu điểm và hạn chế của CBOW

**Ưu điểm:**

- Có thể gộp nhiều context tokens vào một dự đoán.
- Nhiều từ ngữ cảnh cùng đóng góp tín hiệu cho một target.
- Thường huấn luyện nhanh hơn Skip-gram trong một số cấu hình/corpus.
- Hữu ích khi muốn vector tốt cho các từ tương đối phổ biến.

**Hạn chế:**

- Trung bình context làm mất thứ tự từ.
- Tín hiệu của một từ hiếm có thể bị pha loãng bởi các từ phổ biến trong cửa sổ.
- Dự đoán một target từ context tổng hợp có thể không nhấn mạnh riêng từng cặp center-context.

CBOW là mô hình bag-of-words cục bộ: nó sử dụng các token trong cửa sổ nhưng không mã hóa thứ tự của chúng theo cách một sequence model làm.

## 6. Skip-gram: dùng từ trung tâm dự đoán ngữ cảnh

Skip-gram đảo chiều bài toán: đầu vào là từ trung tâm c, mục tiêu là dự đoán các từ xuất hiện trong cửa sổ ngữ cảnh.

Với một từ trung tâm c và tập context `\mathcal C(c)`, objective full softmax:

\[
\mathcal L_{\text{SG}}=
-\sum_{o\in\mathcal C(c)}
\log P(o\mid c),
\]

trong đó:

\[
P(o\mid c)=
\frac{\exp(v'_o{}^\top v_c)}
{\sum_{w=1}^{V}\exp(v'_w{}^\top v_c)}.
\]

Mỗi cặp center-context tạo một tín hiệu học. Nếu cửa sổ có bốn từ ngữ cảnh, từ trung tâm tạo bốn training pairs.

### 6.1. Vì sao Skip-gram thường hữu ích cho từ hiếm?

Một từ hiếm khi xuất hiện vẫn có thể tạo ra nhiều cặp center-context mỗi lần nó xuất hiện, tùy kích thước cửa sổ. Vì vậy Skip-gram có thể học vector cho từ ít gặp tốt hơn trong một số thiết lập so với CBOW.

Điều này không bảo đảm từ cực hiếm có embedding đáng tin cậy. Nếu số lần xuất hiện quá ít hoặc ngữ cảnh nhiễu, vector vẫn có phương sai lớn.

### 6.2. CBOW và Skip-gram

| Tiêu chí | CBOW | Skip-gram |
|---|---|---|
| Đầu vào | Nhiều context tokens | Một center token |
| Mục tiêu | Dự đoán center | Dự đoán context |
| Tạo cặp học | Một context tổng hợp → target | Nhiều cặp center-context |
| Tín hiệu từ hiếm | Có thể bị pha loãng khi gộp context | Một lần xuất hiện có thể tạo nhiều cặp |
| Tốc độ | Thường nhanh hơn trong một số cấu hình | Có thể tạo nhiều ví dụ hơn |
| Thứ tự context | Bỏ qua trong bag-of-words | Bỏ qua thứ tự trong cửa sổ chuẩn |

Không có mô hình luôn tốt hơn. Cần lựa chọn dựa trên kích thước corpus, phân bố tần suất, ngân sách huấn luyện và tác vụ đánh giá.

## 7. Full softmax và chi phí từ vựng lớn

Trong softmax, mỗi input representation cần tính score với mọi từ trong từ vựng:

\[
Z=\sum_{w=1}^{V}\exp(v'_w{}^\top h).
\]

Nếu V rất lớn, tính denominator và gradient trên toàn bộ từ vựng tốn chi phí. Với Skip-gram, mỗi cặp center-context đều có thể yêu cầu một phép softmax đầy đủ.

Word2Vec phổ biến các kỹ thuật thay thế để giảm chi phí:

1. Negative sampling.
2. Hierarchical softmax.

Hai kỹ thuật này thay đổi cách tối ưu và diễn giải objective; không nên xem chúng là cùng một thuật toán.

## 8. Negative sampling

Negative sampling biến bài toán dự đoán nhiều lớp thành bài toán phân biệt cặp thật và cặp nhiễu.

Với cặp dương (c,o), mô hình muốn score `v'_o{}^\top v_c` cao. Ta lấy K từ nhiễu `n_1,\ldots,n_K` từ phân phối noise `P_n(w)` và muốn score các cặp (c,n_k) thấp.

Objective cho một cặp trung tâm-context:

\[
\log\sigma(v'_o{}^\top v_c)
+
\sum_{k=1}^{K}
\mathbb E_{n_k\sim P_n}
\left[
\log\sigma(-v'_{n_k}{}^\top v_c)
\right].
\]

Trong đó:

\[
\sigma(x)=\frac{1}{1+\exp(-x)}.
\]

Khi huấn luyện, ta tối đa hóa objective trên; tương đương tối thiểu hóa giá trị âm của nó.

### 8.1. Phân phối lấy negative samples

Một lựa chọn phổ biến trong Word2Vec là:

\[
P_n(w)=
\frac{f(w)^{3/4}}
{\sum_{u\in\mathcal V}f(u)^{3/4}},
\]

với `f(w)` là tần suất từ trong corpus. Lũy thừa 3/4 làm phẳng phân phối so với unigram thô: từ phổ biến vẫn có cơ hội được lấy, nhưng không áp đảo nhiều như khi lấy trực tiếp theo tần suất.

Đây là lựa chọn thực nghiệm kinh điển, không phải phân phối tối ưu cho mọi ngôn ngữ/corpus.

### 8.2. Vai trò của K

- K nhỏ: mỗi positive pair có ít negative comparisons, huấn luyện rẻ hơn.
- K lớn: tín hiệu phân biệt mạnh hơn nhưng tăng chi phí và có thể làm objective quá tập trung vào noise distribution.
- Với corpus lớn, K vừa phải có thể tạo trade-off tốt giữa tốc độ và chất lượng.

Không có một giá trị K duy nhất cho mọi bài toán. Hãy ghi K, noise distribution và preprocessing trong cấu hình thí nghiệm.

### 8.3. Negative sampling không phải full softmax

Negative sampling không tính xác suất chuẩn hóa trên toàn bộ từ vựng. Nó học phân biệt positive pairs với negative samples được lấy từ noise distribution. Vì vậy, score sigmoid trong objective không nên được diễn giải trực tiếp là xác suất từ tiếp theo trên toàn vocabulary.

### 8.4. Quan hệ với PMI

Dưới các giả định và điều kiện nhất định, Skip-gram with negative sampling có liên hệ với việc factorize một dạng shifted pointwise mutual information (PMI) giữa từ trung tâm và từ ngữ cảnh. Trực giác là mô hình học những cặp xuất hiện cùng nhau nhiều hơn mức kỳ vọng theo phân phối biên.

Đây là một liên hệ lý thuyết hữu ích để hiểu embedding, không có nghĩa mọi Word2Vec implementation chính xác bằng một lần phân rã ma trận PMI đơn giản. Subsampling, dynamic window, negative distribution, smoothing và tối ưu hữu hạn đều ảnh hưởng kết quả.

## 9. Hierarchical softmax

Hierarchical softmax thay softmax phẳng trên V từ bằng một cây nhị phân. Mỗi từ là một lá; để dự đoán một từ, mô hình đi theo đường từ gốc đến lá và nhân xác suất các quyết định nhánh.

Nếu độ sâu cây cân bằng xấp xỉ `\log_2 V`, số quyết định cho một từ có thể giảm từ O(V) xuống O(log V).

### 9.1. Trực giác

Thay vì chọn một trong 100.000 từ bằng cách tính tất cả score, mô hình lần lượt chọn nhánh trái/phải trong cây cho đến khi tới lá tương ứng. Mỗi nút trong có vector tham số dùng để tính xác suất đi tiếp.

### 9.2. Negative sampling và hierarchical softmax

| Tiêu chí | Negative sampling | Hierarchical softmax |
|---|---|---|
| Bài toán | Positive pair vs sampled negatives | Chuỗi quyết định trên đường tới lá |
| Số phép tính | Tỷ lệ với K | Tỷ lệ với độ sâu cây |
| Phân phối noise | Cần chọn noise distribution | Không cần lấy negative samples |
| Tối ưu | Logistic objectives cho cặp | Xác suất đường đi trong cây |
| Đặc điểm | Học phân biệt cặp hiệu quả | Có thể phù hợp khi muốn mô hình hóa phân phối từ vựng |

Hai kỹ thuật có thể được hỗ trợ theo các cách khác nhau tùy implementation. Khi dùng thư viện, đọc đúng lựa chọn cấu hình thay vì giả định cả hai luôn chạy cùng lúc.

## 10. Preprocessing và tạo dữ liệu cho Word2Vec

Embedding chỉ học được từ các token mà pipeline đưa vào. Sai khác nhỏ trong tokenizer hoặc normalization có thể tạo ra vocabulary và co-occurrence khác đáng kể.

### 10.1. Tokenization và chuẩn hóa

Một pipeline thường gồm:

1. Chuẩn hóa Unicode và quy tắc viết hoa/thường theo mục tiêu.
2. Tách câu và token hóa.
3. Xử lý dấu câu, ký hiệu, số, URL hoặc từ đặc biệt.
4. Xác định cách xử lý từ quá hiếm.
5. Tạo vocabulary và ánh xạ token sang ID.

Với tiếng Việt, khoảng trắng thường phân tách âm tiết chứ không phải lúc nào cũng phân tách từ hoàn chỉnh. Các từ nhiều âm tiết như “học máy”, “trí tuệ nhân tạo” có thể bị tách thành các token rời nếu không dùng word segmentation phù hợp. Khi đó, embedding học phân bố âm tiết thay vì phân bố từ theo ý định.

Cần thống nhất tokenizer giữa train, validation, test và khi triển khai. Chuẩn hóa Unicode, dấu thanh, viết hoa, dấu gạch nối và từ ghép cũng có thể ảnh hưởng việc tra cứu từ.

### 10.2. Min count và từ hiếm

Từ xuất hiện dưới một ngưỡng min_count thường bị loại khỏi vocabulary để giảm nhiễu và chi phí. Tuy nhiên, ngưỡng cao có thể loại tên riêng, thuật ngữ chuyên ngành hoặc lớp từ hiếm quan trọng.

Hãy xem phân bố tần suất và tỷ lệ token bị loại trước khi chọn min_count. Trong corpus chuyên ngành, từ hiếm có thể mang thông tin quan trọng hơn từ chức năng phổ biến.

### 10.3. Subsampling từ quá phổ biến

Các từ rất phổ biến như “là”, “và”, “của” có thể xuất hiện trong quá nhiều context windows và làm loãng tín hiệu. Word2Vec thường dùng subsampling để giảm xác suất giữ lại token phổ biến.

Một dạng công thức minh họa cho xác suất giữ token là:

\[
P_{\text{keep}}(w)
=
\min\left(
1,
\left(\sqrt{\frac{f(w)}{t}}+1\right)\frac{t}{f(w)}
\right),
\]

với `f(w)` là tần suất tương đối và t là ngưỡng nhỏ. Công thức triển khai có thể dùng biến thể/định nghĩa tần suất khác. Mục tiêu là giảm số lần xuất hiện của từ quá phổ biến trong training pairs.

### 10.4. Cửa sổ ngữ cảnh và câu

Training pairs thường không đi qua ranh giới câu. Nếu nối các câu mà không đánh dấu ranh giới, từ cuối câu có thể bị xem là context của từ đầu câu kế tiếp, tạo cặp không hợp lý.

Cần giữ ranh giới câu, xử lý văn bản quá dài và tránh tạo cửa sổ xuyên qua document boundaries nếu các tài liệu độc lập.

## 11. GloVe: học từ thống kê đồng xuất hiện toàn cục

GloVe (Global Vectors for Word Representation) xây dựng ma trận đồng xuất hiện từ-ngữ cảnh từ corpus. Phần tử `X_{ij}` biểu diễn số lần từ i xuất hiện trong ngữ cảnh của từ j theo quy tắc cửa sổ đã chọn.

GloVe học vector từ và vector context sao cho tích vô hướng của chúng cùng bias giải thích log co-occurrence:

\[
w_i^\top\tilde w_j+b_i+\tilde b_j
\approx \log X_{ij}.
\]

Khác với Word2Vec tạo các cặp huấn luyện từ cửa sổ rồi dự đoán, GloVe trực tiếp tối ưu một hàm mục tiêu trên thống kê đồng xuất hiện đã tổng hợp.

### 11.1. Ma trận co-occurrence

Với vocabulary kích thước V, ma trận X có shape `V\times V`. Nếu corpus lớn, X thường rất thưa: chỉ một phần nhỏ cặp từ-ngữ cảnh cùng xuất hiện.

Một cách xây dựng thường gặp:

- Duyệt từng token làm từ trung tâm.
- Với các token trong cửa sổ xung quanh, tăng co-occurrence count.
- Có thể giảm trọng số theo khoảng cách, ví dụ context cách 1 có trọng số lớn hơn context cách 4.
- Chỉ lưu các cặp có count khác 0.

Nếu dùng trọng số nghịch đảo khoảng cách, một cặp cách nhau r vị trí có thể đóng góp `1/r` thay vì 1. Đây là một quy ước xây dựng ma trận; cần ghi rõ trong thí nghiệm.

### 11.2. Hàm mục tiêu GloVe

Hàm mục tiêu chuẩn có dạng:

\[
J=
\sum_{i,j=1}^{V}
f(X_{ij})
\left(
w_i^\top\tilde w_j+b_i+\tilde b_j-\log X_{ij}
\right)^2,
\]

trong đó tổng thực tế chỉ cần xét các cặp có `X_{ij}>0`.

Hàm trọng số:

\[
f(x)=
\begin{cases}
(x/x_{\max})^\alpha,&x<x_{\max},\\
1,&x\ge x_{\max}.
\end{cases}
\]

- `x_{\max}` điều khiển điểm bão hòa của trọng số.
- `\alpha` điều khiển mức tăng trọng số với count nhỏ.
- Các cặp cực hiếm có trọng số nhỏ để giảm ảnh hưởng của thống kê kém tin cậy.
- Các cặp rất phổ biến không tăng trọng số vô hạn.

### 11.3. Vì sao dùng log co-occurrence?

Count đồng xuất hiện có phân bố lệch mạnh: một số cặp rất phổ biến, phần lớn cặp khác hiếm. Log làm giảm độ chênh thang giá trị, giúp mô hình học quan hệ tương đối ổn định hơn.

GloVe kết hợp thống kê toàn cục trong X với biểu diễn vector có số chiều thấp. Đây là một dạng factorization có trọng số của log co-occurrence matrix.

### 11.4. Word vectors và context vectors

GloVe học hai bộ vector:

- `w_i` cho từ i.
- `\tilde w_j` cho vai trò context của từ j.

Sau huấn luyện, một cách thường dùng để tạo embedding cuối là `w_i+\tilde w_i` hoặc lấy trung bình hai vector. Một số pipeline chỉ dùng w_i. Hãy ghi rõ quy tắc trích xuất vì nó ảnh hưởng vector và kết quả downstream.

## 12. Word2Vec và GloVe: điểm giống và khác

| Tiêu chí | Word2Vec | GloVe |
|---|---|---|
| Tín hiệu học | Các cặp từ trung tâm–ngữ cảnh | Ma trận thống kê đồng xuất hiện |
| Mục tiêu | Dự đoán context hoặc center | Khớp log co-occurrence có trọng số |
| Kiến trúc/thuật toán | CBOW, Skip-gram; softmax, negative sampling hoặc hierarchical softmax | Factorization có trọng số với word/context vectors |
| Tính cục bộ/toàn cục | Tạo ví dụ từ cửa sổ cục bộ, tối ưu stochastic | Tổng hợp thống kê toàn corpus trước khi tối ưu |
| Từ hiếm | Phụ thuộc số cặp học và sampling | Count thấp được weighting giảm ảnh hưởng |
| Tài nguyên | Cần duyệt corpus và tạo cặp; negative sampling giảm chi phí | Cần xây co-occurrence statistics và lưu các cặp thưa |
| Kết quả | Static word vectors | Static word vectors |
| Hạn chế chung | Đa nghĩa, OOV, phụ thuộc corpus | Đa nghĩa, OOV, phụ thuộc corpus |

Không nên kết luận một phương pháp luôn tốt hơn. Word2Vec có thể thuận tiện khi muốn học trực tiếp từ stream/corpus bằng stochastic updates. GloVe hữu ích khi muốn khai thác thống kê đồng xuất hiện đã tổng hợp. Kết quả phụ thuộc dữ liệu, tokenizer, vocabulary, vector dimension và đánh giá downstream.

## 13. Hình học của embedding

Sau khi học, mỗi từ được biểu diễn bởi vector `v_w`. Một cách so sánh phổ biến là cosine similarity:

\[
\operatorname{cos}(u,v)
=
\frac{u^\top v}{\|u\|_2\|v\|_2}.
\]

Cosine similarity ít phụ thuộc độ lớn tuyệt đối của vector, tập trung vào góc giữa chúng.

### 13.1. Nearest neighbors

Với từ truy vấn w, ta tính cosine similarity giữa vector của w và các từ khác, rồi lấy top-k. Kết quả có thể giúp khám phá:

- Từ gần nghĩa hoặc gần chủ đề.
- Từ thường xuất hiện trong cùng ngữ cảnh.
- Biến thể chính tả hoặc thuật ngữ trong cùng miền.
- Các từ bị nhiễu do corpus hoặc preprocessing.

Nearest neighbors là công cụ chẩn đoán, không phải đánh giá đầy đủ chất lượng embedding. Nếu từ gần nhất là từ không liên quan, cần xem tần suất, ngữ cảnh và dữ liệu huấn luyện.

### 13.2. Vector analogy

Một ví dụ kinh điển là phép tính:

\[
v_{\text{king}}-v_{\text{man}}+v_{\text{woman}}
\approx v_{\text{queen}}.
\]

Ý tưởng là một số quan hệ có thể được biểu diễn gần như bằng hướng dịch chuyển trong không gian vector.

Tuy nhiên, analogy score phụ thuộc vocabulary, tần suất, metric và tập câu hỏi. Quan hệ ngôn ngữ không phải lúc nào cũng tuyến tính; kết quả tốt trên benchmark analogy không bảo đảm mô hình hiểu ngữ nghĩa hoặc suy luận đúng trong mọi câu.

### 13.3. Similarity không phải đồng nghĩa

“mèo” và “chó” có thể gần nhau vì cùng là vật nuôi và xuất hiện trong ngữ cảnh tương tự. “bác sĩ” và “bệnh viện” cũng có thể gần nhau vì quan hệ liên tưởng. Cosine similarity đo gần nhau trong không gian học được, không gắn nhãn quan hệ là đồng nghĩa, trái nghĩa, thuộc tính hay liên quan chủ đề.

## 14. Giới hạn của embedding tĩnh

Embedding tĩnh gán một vector cho mỗi mục từ trong vocabulary:

\[
v(w,\text{context}_1)=v(w,\text{context}_2).
\]

Cùng một từ có vector giống nhau trong mọi câu. Đây là khác biệt quan trọng so với contextual embeddings của các mô hình ngôn ngữ hiện đại.

### 14.1. Từ đa nghĩa (polysemy)

Từ “bank” trong tiếng Anh có thể chỉ ngân hàng hoặc bờ sông. Một embedding tĩnh phải dùng một vector để tổng hợp các ngữ cảnh khác nhau. Nếu corpus chứa cả hai nghĩa, vector có thể nằm ở vị trí pha trộn, không đại diện tốt cho từng nghĩa riêng.

Tiếng Việt cũng có từ/cụm từ đa nghĩa hoặc phụ thuộc ngữ cảnh. Ví dụ một từ có thể được dùng theo nghĩa chuyên ngành và nghĩa phổ thông. Một vector tĩnh không thay đổi khi câu làm rõ nghĩa.

### 14.2. Không mô hình hóa ngữ cảnh câu hiện tại

Câu “con đường này rất sáng” và “ý tưởng của bạn rất sáng” dùng từ “sáng” theo sắc thái khác nhau. Embedding tĩnh tra cùng một vector cho token đó. Mô hình downstream có thể học thêm từ các từ xung quanh, nhưng bản thân embedding không tạo vector riêng theo câu.

Contextual embedding tạo biểu diễn token dựa trên toàn bộ ngữ cảnh được mô hình nhìn thấy:

\[
h_t=f(x_1,\ldots,x_L)_t.
\]

Vì vậy cùng một token có thể có biểu diễn khác nhau ở hai câu.

### 14.3. Từ ngoài từ vựng (OOV)

Word2Vec/GloVe chuẩn thường có bảng vector chỉ cho vocabulary đã học. Từ mới, tên riêng mới, lỗi chính tả hoặc thuật ngữ mới không có vector trực tiếp.

Một số cách xử lý:

- Dùng vector UNK chung, nhưng mất khác biệt giữa các từ mới.
- Bổ sung vocabulary và huấn luyện/tinh chỉnh lại.
- Dùng subword/character embeddings như FastText để tạo vector từ các thành phần nhỏ.
- Chuyển sang tokenizer/subword model và contextual encoder.

Không có cách xử lý OOV miễn phí: mỗi lựa chọn có trade-off về khả năng tổng quát hóa và chi phí.

### 14.4. Không biểu diễn thứ tự và compositionality đầy đủ

Word2Vec CBOW/Skip-gram chuẩn dựa trên bag-of-words context. GloVe dựa trên co-occurrence counts. Chúng không trực tiếp mã hóa đầy đủ thứ tự cú pháp trong câu hoặc cách ý nghĩa của cụm được tạo từ các thành phần.

Ví dụ “chó đuổi mèo” và “mèo đuổi chó” chứa cùng các từ nhưng quan hệ chủ thể–đối tượng khác nhau. Một word embedding tĩnh riêng lẻ không thể biểu diễn sự đảo vai trò này; cần một sequence model hoặc contextual encoder xử lý cấu trúc câu.

### 14.5. Phụ thuộc miền dữ liệu

Từ “transformer” trong corpus điện tử, cơ khí và NLP có thể mang các ngữ cảnh rất khác. Embedding học trên tin tức phổ thông có thể không phù hợp tài liệu y khoa, pháp lý hoặc kỹ thuật.

Có thể huấn luyện trên corpus chuyên ngành hoặc tiếp tục cập nhật embedding bằng dữ liệu miền đích. Tuy nhiên, tinh chỉnh trên corpus nhỏ có thể làm vector lệch hoặc quên quan hệ học từ corpus lớn.

### 14.6. Bias và chất lượng corpus

Embedding có thể phản ánh định kiến, mất cân bằng và cách mô tả thiên lệch trong dữ liệu. Các phép analogy từng bộc lộ những quan hệ giới tính/nghề nghiệp không mong muốn. Việc dùng embedding trong hệ thống tuyển dụng, xếp hạng hoặc ra quyết định có thể truyền các bias đó vào đầu ra.

Cần kiểm tra corpus, đánh giá theo nhóm, tránh coi vector là biểu diễn trung lập của thế giới và thiết kế biện pháp giảm thiểu phù hợp với ứng dụng.

### 14.7. Từ hiếm và vector không ổn định

Vector của từ hiếm được cập nhật ít lần. Một vài context windows có thể quyết định mạnh hướng vector, khiến kết quả nhạy với seed và corpus sample. Cần theo dõi số lần xuất hiện, độ phủ vocabulary và độ ổn định qua nhiều seed.

## 15. Embedding tĩnh và contextual embedding

| Tiêu chí | Static embeddings (Word2Vec/GloVe) | Contextual embeddings |
|---|---|---|
| Vector của một từ | Cố định theo vocabulary | Thay đổi theo câu/ngữ cảnh |
| Cơ chế | Học phân bố từ-ngữ cảnh hoặc co-occurrence | Encoder xử lý chuỗi và tạo hidden states |
| Đa nghĩa | Gộp các nghĩa vào một vector | Có thể phân biệt nghĩa theo ngữ cảnh |
| OOV | Thường cần UNK/subword/bổ sung vocabulary | Phụ thuộc tokenizer; subword thường hỗ trợ từ mới tốt hơn |
| Chi phí suy luận | Tra cứu vector rất rẻ | Cần chạy encoder |
| Bộ nhớ | Ma trận vocabulary × dimension | Model weights và activations/cache |
| Dùng phù hợp | Baseline nhẹ, feature đơn giản, tài nguyên hạn chế | Nhiệm vụ cần ngữ cảnh, cú pháp và ngữ nghĩa câu |

Contextual embeddings không tự động tốt hơn trong mọi tình huống. Nếu tác vụ đơn giản, dữ liệu ít hoặc latency rất chặt, embedding tĩnh có thể là baseline hiệu quả. Nếu cần phân biệt nghĩa theo câu hoặc xử lý quan hệ dài, contextual encoder thường có lợi thế biểu diễn.

### 15.1. Có thể kết hợp embedding tĩnh với neural network không?

Có. Một mô hình có thể dùng pretrained Word2Vec/GloVe làm embedding layer rồi:

- Freeze vector để giữ biểu diễn gốc.
- Fine-tune vector trên task-specific data.
- Ghép với character/subword features.
- Dùng CNN/RNN/Transformer phía sau để tổng hợp thứ tự và ngữ cảnh.

Cần kiểm tra tokenizer và vocabulary tương thích. Nếu token ID trong pipeline khác thứ tự với embedding file, mô hình sẽ tra sai vector dù shape vẫn hợp lệ.

## 16. Đánh giá embedding

Đánh giá embedding có hai nhóm lớn: intrinsic và extrinsic.

### 16.1. Intrinsic evaluation

Đo trực tiếp các thuộc tính của vector mà không huấn luyện một tác vụ downstream đầy đủ.

**Word similarity:** so cosine similarity của cặp từ với điểm đánh giá của con người, thường dùng Spearman correlation. Cần xem dataset ngôn ngữ, miền và quy mô từ vựng.

**Word analogy:** kiểm tra phép tính vector cho quan hệ như thủ đô–quốc gia hoặc quan hệ hình thái. Kết quả có thể bị ảnh hưởng bởi tần suất và vocabulary coverage.

**Nearest-neighbor inspection:** xem các từ gần nhất cho một số thuật ngữ đại diện. Đây là phân tích định tính, dễ phát hiện tokenization lỗi hoặc corpus bias.

Intrinsic metrics có ích để hiểu hình học, nhưng không bảo đảm embedding tốt cho classification, retrieval hoặc sequence labeling.

### 16.2. Extrinsic evaluation

Dùng embedding trong một tác vụ downstream và đo metric của tác vụ:

- Text classification: accuracy, macro-F1, weighted-F1.
- Named entity recognition: precision, recall, F1 theo span.
- Search/retrieval: Recall@k, MRR, nDCG.
- Sentiment analysis: macro-F1 hoặc metric phù hợp phân bố lớp.
- Sequence labeling: span-level F1 hoặc token-level metrics theo benchmark.

So sánh embedding cần giữ classifier, split, tokenizer và tuning budget tương đương. Có thể báo cả kết quả freeze embeddings và fine-tune embeddings để tách chất lượng biểu diễn ban đầu với khả năng thích nghi.

### 16.3. Vocabulary coverage và OOV rate

Ngoài metric task, báo:

\[
\text{Coverage}
=
\frac{\text{số token có vector}}
{\text{tổng số token cần biểu diễn}}.
\]

OOV rate là phần bù của coverage theo định nghĩa đếm token tương ứng. Nên đo coverage theo token occurrences và theo unique token types; hai số có thể khác nhau đáng kể.

### 16.4. Kiểm tra độ ổn định

Huấn luyện nhiều seed hoặc dùng nhiều sample corpus để xem nearest neighbors và downstream scores thay đổi ra sao. Nếu vector của từ hiếm thay đổi mạnh, không nên kết luận quan hệ ngữ nghĩa chỉ từ một lần chạy.

## 17. Thực hành Gensim: huấn luyện Word2Vec

Gensim cung cấp lớp Word2Vec để huấn luyện CBOW hoặc Skip-gram. Ví dụ dưới đây dùng corpus nhỏ minh họa; chất lượng embedding thực tế cần corpus lớn và đa dạng hơn.

```python
from gensim.models import Word2Vec

sentences = [
    ["mô_hình", "học", "máy", "dữ_liệu"],
    ["mạng", "nơ_ron", "học", "đặc_trưng"],
    ["mô_hình", "học", "biểu_diễn", "văn_bản"],
    ["dữ_liệu", "văn_bản", "xử_lý", "ngôn_ngữ"],
    ["mạng", "nơ_ron", "dự_đoán", "đầu_ra"],
]

model = Word2Vec(
    sentences=sentences,
    vector_size=100,
    window=5,
    min_count=1,
    sg=1,              # 1: Skip-gram, 0: CBOW
    negative=5,
    workers=1,
    epochs=20,
    seed=7,
)

vector = model.wv["mô_hình"]
print(vector.shape)

neighbors = model.wv.most_similar("mô_hình", topn=3)
print(neighbors)

similarity = model.wv.similarity("mô_hình", "dữ_liệu")
print(similarity)

model.save("word2vec_demo.model")
```

### 17.1. Đọc cấu hình

- `vector_size` là số chiều embedding.
- `window` là bán kính cửa sổ context tối đa.
- `min_count` là ngưỡng tần suất tối thiểu để giữ từ.
- `sg=1` chọn Skip-gram; `sg=0` chọn CBOW.
- `negative` là số negative samples nếu dùng negative sampling.
- `workers` là số worker huấn luyện.
- `epochs` là số lượt duyệt corpus.
- `seed` hỗ trợ tái lập nhưng không bảo đảm bitwise determinism khi chạy đa luồng hoặc khác môi trường.

Corpus demo quá nhỏ để tạo vector có ý nghĩa tổng quát. Nó chỉ minh họa API và shape. Với corpus lớn, nên dùng iterator thay vì giữ toàn bộ tokenized corpus trong RAM nếu dữ liệu vượt bộ nhớ.

### 17.2. Tải model và kiểm tra OOV

```python
from gensim.models import Word2Vec

loaded = Word2Vec.load("word2vec_demo.model")

word = "nơ_ron"
if word in loaded.wv:
    print(loaded.wv[word])
else:
    print("OOV:", word)
```

Với vocabulary lớn, kiểm tra bằng tập từ thực tế trong validation/test và báo tỷ lệ OOV. Không chỉ kiểm tra vài từ phổ biến.

## 18. Thực hành PyTorch: Skip-gram với negative sampling

Ví dụ sau minh họa objective Skip-gram negative sampling. Giả sử đã có vocabulary, token IDs và các cặp (center, positive context) được tạo từ cửa sổ. Ta lấy K negative context IDs cho mỗi cặp.

### 18.1. Tạo cặp center-context

```python
def make_skipgram_pairs(token_ids, window_size=2):
    pairs = []
    n = len(token_ids)

    for center_pos, center_id in enumerate(token_ids):
        left = max(0, center_pos - window_size)
        right = min(n, center_pos + window_size + 1)

        for context_pos in range(left, right):
            if context_pos == center_pos:
                continue
            pairs.append((center_id, token_ids[context_pos]))

    return pairs


token_ids = [4, 7, 2, 9, 3]
pairs = make_skipgram_pairs(token_ids, window_size=2)
print(pairs)
```

Hàm này dùng cửa sổ cố định và giả định toàn bộ token IDs thuộc cùng một câu. Khi xử lý corpus thật, không tạo cặp xuyên qua ranh giới câu. Có thể thêm dynamic window bằng cách lấy bán kính ngẫu nhiên ở mỗi vị trí.

### 18.2. Mô hình và loss

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

class SkipGramNS(nn.Module):
    def __init__(self, vocab_size, embedding_dim):
        super().__init__()
        self.input_embedding = nn.Embedding(vocab_size, embedding_dim)
        self.output_embedding = nn.Embedding(vocab_size, embedding_dim)

        nn.init.uniform_(self.input_embedding.weight, -0.5 / embedding_dim, 0.5 / embedding_dim)
        nn.init.zeros_(self.output_embedding.weight)

    def forward(self, centers, positives, negatives):
        # centers: (batch,)
        # positives: (batch,)
        # negatives: (batch, K)
        center_vec = self.input_embedding(centers)
        pos_vec = self.output_embedding(positives)
        neg_vec = self.output_embedding(negatives)

        pos_score = (center_vec * pos_vec).sum(dim=-1)
        neg_score = torch.bmm(
            neg_vec,
            center_vec.unsqueeze(-1),
        ).squeeze(-1)

        pos_loss = F.logsigmoid(pos_score)
        neg_loss = F.logsigmoid(-neg_score).sum(dim=-1)

        return -(pos_loss + neg_loss).mean()


vocab_size = 1000
embedding_dim = 64
num_negatives = 5

model = SkipGramNS(vocab_size, embedding_dim)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

centers = torch.tensor([4, 7, 2, 9], dtype=torch.long)
positives = torch.tensor([7, 2, 9, 3], dtype=torch.long)
negatives = torch.randint(
    0, vocab_size, (len(centers), num_negatives)
)

loss = model(centers, positives, negatives)
optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()

print(float(loss.detach()))
```

### 18.3. Lấy negative samples theo tần suất

Trong huấn luyện thực, negative IDs nên được lấy theo noise distribution đã chọn, thường dựa trên tần suất từ mũ 3/4:

```python
# counts: tensor chứa số lần xuất hiện của từng token trong vocabulary
counts = torch.randint(1, 1000, (vocab_size,), dtype=torch.float32)

noise_weights = counts.pow(0.75)
noise_weights = noise_weights / noise_weights.sum()

batch_size = 32
negative_ids = torch.multinomial(
    noise_weights,
    num_samples=batch_size * num_negatives,
    replacement=True,
).view(batch_size, num_negatives)
```

Đây là minh họa lấy mẫu. Pipeline production cần đồng bộ negative IDs với positive pairs, xử lý trường hợp negative trùng positive theo lựa chọn implementation và tối ưu sampler cho corpus lớn. Ví dụ code ở trên chưa loại bỏ collision.

### 18.4. Trích xuất embedding

```python
# Thường dùng input embeddings làm word vectors.
word_vectors = model.input_embedding.weight.detach()

# Một lựa chọn khác là kết hợp input và output embeddings.
combined_vectors = (
    model.input_embedding.weight
    + model.output_embedding.weight
).detach()

print(word_vectors.shape)
print(combined_vectors.shape)
```

Không có quy tắc phổ quát rằng phải dùng input, output hay tổng hai vector. Hãy đánh giá các lựa chọn trên validation/downstream task.

## 19. Thực hành PyTorch: objective GloVe

GloVe cần các cặp từ-ngữ cảnh có count dương. Ví dụ dưới đây minh họa cách tính weighted squared error cho một batch các nonzero co-occurrence entries.

```python
import torch
import torch.nn as nn

class GloveModel(nn.Module):
    def __init__(self, vocab_size, embedding_dim):
        super().__init__()
        self.word = nn.Embedding(vocab_size, embedding_dim)
        self.context = nn.Embedding(vocab_size, embedding_dim)
        self.word_bias = nn.Embedding(vocab_size, 1)
        self.context_bias = nn.Embedding(vocab_size, 1)

        nn.init.uniform_(self.word.weight, -0.5 / embedding_dim, 0.5 / embedding_dim)
        nn.init.uniform_(self.context.weight, -0.5 / embedding_dim, 0.5 / embedding_dim)
        nn.init.zeros_(self.word_bias.weight)
        nn.init.zeros_(self.context_bias.weight)

    def forward(self, word_ids, context_ids):
        w = self.word(word_ids)
        c = self.context(context_ids)
        dot = (w * c).sum(dim=-1)
        b1 = self.word_bias(word_ids).squeeze(-1)
        b2 = self.context_bias(context_ids).squeeze(-1)
        return dot + b1 + b2


def glove_loss(predicted_log_count, counts, x_max=100.0, alpha=0.75):
    weights = torch.where(
        counts < x_max,
        (counts / x_max).pow(alpha),
        torch.ones_like(counts),
    )
    errors = predicted_log_count - counts.log()
    return (weights * errors.square()).mean()


model = GloveModel(vocab_size=500, embedding_dim=50)

word_ids = torch.tensor([1, 3, 7, 12])
context_ids = torch.tensor([4, 2, 8, 10])
co_counts = torch.tensor([2., 5., 30., 200.])

pred = model(word_ids, context_ids)
loss = glove_loss(pred, co_counts)

optimizer = torch.optim.Adagrad(model.parameters(), lr=0.05)
optimizer.zero_grad(set_to_none=True)
loss.backward()
optimizer.step()

print(float(loss.detach()))
```

Đây là một bước cập nhật trên các cặp co-occurrence có sẵn, không phải pipeline hoàn chỉnh để xây ma trận X. Cần xây counts từ corpus, lưu các cặp thưa có count dương, shuffle mini-batches và huấn luyện qua nhiều epochs. Với dữ liệu thật, cần cân nhắc memory khi lưu co-occurrence entries.

### 19.1. Tạo vector GloVe cuối

```python
word_vectors = (
    model.word.weight + model.context.weight
).detach()

print(word_vectors.shape)
```

Nếu dùng embedding cho downstream model, hãy lưu cả vocabulary mapping, tokenizer/normalization config và quy tắc kết hợp word/context vectors. Chỉ lưu ma trận số mà không lưu mapping sẽ khiến vector không thể tra cứu chính xác.

## 20. Thiết kế thí nghiệm so sánh Word2Vec và GloVe

Mục tiêu là xác định phương pháp nào phù hợp với corpus và tác vụ, không tìm một phương pháp tốt nhất trong mọi trường hợp.

### 20.1. Câu hỏi nghiên cứu

- CBOW và Skip-gram khác nhau thế nào trên từ phổ biến và từ hiếm?
- Negative sampling với các giá trị K khác nhau ảnh hưởng chất lượng/tốc độ ra sao?
- Thay đổi context window làm thay đổi nearest neighbors thế nào?
- Word2Vec và GloVe khác nhau ra sao trên word similarity và downstream task?
- Embedding dimension lớn hơn có cải thiện chất lượng hay chỉ tăng bộ nhớ?
- Min_count và subsampling ảnh hưởng coverage và từ hiếm thế nào?
- Corpus chuyên ngành có cải thiện metric miền đích không?
- Embedding tĩnh giảm hiệu năng bao nhiêu khi ngữ cảnh đa nghĩa quan trọng?

### 20.2. Baseline và ablation

Có thể so sánh:

1. Random embeddings được huấn luyện cùng downstream model.
2. Word2Vec CBOW.
3. Word2Vec Skip-gram + negative sampling.
4. Word2Vec Skip-gram + hierarchical softmax nếu implementation hỗ trợ.
5. GloVe với cùng corpus/tokenizer.
6. FastText/subword embedding để kiểm tra tác động của OOV và hình thái từ.
7. Contextual encoder làm baseline mạnh hơn nếu ngân sách cho phép.

Nếu mục tiêu chỉ là so sánh Word2Vec và GloVe, hãy giữ cùng corpus, tokenizer, vocabulary policy, vector dimension và cách đánh giá. Nếu các phương pháp cần cấu hình khác nhau, ghi rõ tuning budget và số lần thử.

### 20.3. Metric nên báo

| Nhóm | Metric/quan sát | Ý nghĩa |
|---|---|---|
| Coverage | Token coverage, type coverage, OOV rate | Mức độ embedding biểu diễn được dữ liệu |
| Intrinsic | Spearman trên word similarity | Tương quan với đánh giá độ gần nghĩa |
| Intrinsic | Analogy accuracy | Khả năng biểu diễn một số quan hệ tuyến tính |
| Qualitative | Nearest-neighbor audit | Phát hiện lỗi tokenization, bias và domain mismatch |
| Downstream | Accuracy/F1 hoặc metric task | Giá trị thực tế của embedding |
| Robustness | Kết quả theo seed/domain/noisy text | Độ ổn định khi điều kiện thay đổi |
| Efficiency | Thời gian train, lookup latency, memory | Chi phí xây dựng và sử dụng |

### 20.4. Kiểm soát công bằng

- Dùng cùng train/validation/test split.
- Không dùng văn bản test để xây vocabulary/co-occurrence nếu mục tiêu là đánh giá generalization nghiêm ngặt.
- Dùng cùng tokenizer, sentence segmentation và normalization.
- Ghi rõ min_count, window, vector dimension, negative K, noise distribution và epochs.
- Dùng cùng downstream classifier hoặc cùng kiến trúc đánh giá.
- Tuning hyperparameters trên validation, không chọn theo test.
- Chạy nhiều seed khi có ngân sách và báo mean ± SD.
- Báo cả chất lượng và coverage; không bỏ qua OOV.

## 21. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Nhiều từ OOV | Tokenizer/normalization khác nhau hoặc min_count quá cao | Đo coverage và so token examples |
| Từ ghép tiếng Việt bị tách sai | Chưa word-segment hoặc pipeline train/inference khác nhau | Kiểm tra tokenization của câu mẫu |
| Nearest neighbors toàn từ phổ biến | Subsampling, vocabulary hoặc corpus chưa phù hợp | Kiểm tra tần suất và context windows |
| Từ hiếm có vector vô nghĩa | Quá ít training pairs | Xem count, thử min_count hoặc subword |
| Từ đa nghĩa có vector pha trộn | Static embedding gộp mọi context | Kiểm tra từng sense; cân nhắc contextual encoder |
| Similarity cao nhưng không đồng nghĩa | Từ liên quan chủ đề/cùng ngữ cảnh | Phân biệt semantic relation với synonymy |
| Analogy score thấp | Vocabulary thiếu, quan hệ không tuyến tính hoặc corpus lệch | Kiểm tra coverage và nearest neighbors |
| Loss giảm nhưng downstream không tăng | Objective pretraining không khớp task | Đánh giá extrinsic và thử fine-tuning |
| GloVe loss NaN | Count bằng 0 đưa vào log hoặc dtype/weight sai | Chỉ dùng nonzero counts, kiểm tra finite |
| Word2Vec train rất chậm | Vocabulary lớn, K lớn, window lớn hoặc I/O nghẽn | Profile preprocessing, sampling và workers |
| Kết quả thay đổi nhiều theo seed | Corpus nhỏ/từ hiếm hoặc huấn luyện không ổn định | Chạy nhiều seed, báo độ biến thiên |
| Bias trong nearest neighbors | Corpus chứa mất cân bằng/định kiến | Audit theo nhóm và nguồn văn bản |
| Embedding lookup sai từ | Vocabulary mapping không khớp ma trận | Lưu/kiểm tra mapping và tokenizer cùng checkpoint |

## 22. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — One-hot và dense embedding

Một vocabulary có 50.000 từ. So sánh kích thước biểu diễn one-hot với embedding 200 chiều cho một token. Dense embedding có lợi ích gì?

<details>
<summary>Đáp án bài 1</summary>

One-hot có 50.000 phần tử, phần lớn bằng 0; embedding có 200 số thực. Dense embedding giảm chiều biểu diễn và có thể học quan hệ giữa từ qua ngữ cảnh. Ma trận embedding tổng thể vẫn có 50.000 × 200 tham số nếu mỗi từ có vector riêng.

</details>

### Bài 2 — CBOW và Skip-gram

Trong CBOW, mô hình dự đoán token nào? Trong Skip-gram, mô hình dự đoán token nào? Nếu một center token có 4 context tokens thì Skip-gram tạo bao nhiêu cặp dương?

<details>
<summary>Đáp án bài 2</summary>

CBOW dùng context để dự đoán center. Skip-gram dùng center để dự đoán context. Với bốn context tokens, tạo bốn positive center-context pairs.

</details>

### Bài 3 — Negative sampling

Một positive pair được huấn luyện cùng K = 5 negative samples. Mô hình muốn score của positive và negative thay đổi theo hướng nào? Negative sampling có tính softmax trên toàn vocabulary không?

<details>
<summary>Đáp án bài 3</summary>

Mô hình tăng dot product/score của positive pair để `\sigma(s)` gần 1 và giảm score của negative pairs để `\sigma(-s)` gần 1. Negative sampling không tính softmax chuẩn hóa trên toàn vocabulary; nó phân biệt positive với một tập negative được lấy mẫu.

</details>

### Bài 4 — Noise distribution

Vì sao Word2Vec thường dùng unigram frequency mũ 3/4 thay vì lấy negative samples đúng theo tần suất thô?

<details>
<summary>Đáp án bài 4</summary>

Lũy thừa 3/4 làm phẳng phân phối: từ phổ biến vẫn được lấy thường xuyên nhưng ít áp đảo hơn unigram thô. Đây là lựa chọn thực nghiệm hữu ích, không phải quy tắc tối ưu cho mọi corpus.

</details>

### Bài 5 — GloVe objective

Trong hàm mục tiêu GloVe, `X_{ij}` đại diện cho gì? Vì sao dùng `\log X_{ij}` và weighting function `f(X_{ij})`?

<details>
<summary>Đáp án bài 5</summary>

`X_{ij}` là count đồng xuất hiện giữa từ i và context j theo quy tắc cửa sổ. Log làm giảm độ lệch thang count; weighting function giảm ảnh hưởng của cặp quá hiếm và giới hạn trọng số của cặp rất phổ biến.

</details>

### Bài 6 — So sánh Word2Vec và GloVe

Nêu khác biệt chính giữa tín hiệu huấn luyện của Word2Vec và GloVe. Cả hai có tạo contextual embeddings không?

<details>
<summary>Đáp án bài 6</summary>

Word2Vec học từ các nhiệm vụ dự đoán cục bộ center-context; GloVe học từ thống kê co-occurrence toàn corpus qua objective factorization có trọng số. Cả hai tạo static word embeddings, không tạo vector phụ thuộc câu như contextual encoder.

</details>

### Bài 7 — Từ đa nghĩa

Một từ có hai nghĩa xuất hiện trong các nhóm ngữ cảnh khác nhau. Vì sao embedding tĩnh có thể không đại diện tốt cho cả hai nghĩa? Nêu một hướng xử lý.

<details>
<summary>Đáp án bài 7</summary>

Embedding tĩnh gán cùng một vector cho mọi lần xuất hiện, nên vector có thể pha trộn hai sense. Có thể dùng contextual embeddings để tạo vector theo câu, hoặc huấn luyện sense-specific embeddings nếu có dữ liệu/nhãn phù hợp.

</details>

### Bài 8 — OOV và tiếng Việt

Một pipeline train dùng token “học_máy”, nhưng pipeline inference tách thành “học” và “máy”. Vấn đề gì xảy ra? Cần kiểm tra điều gì?

<details>
<summary>Đáp án bài 8</summary>

Token ID và vocabulary không còn khớp; “học_máy” có thể trở thành OOV, còn hai token rời tra vector khác. Cần dùng cùng word segmentation, normalization và tokenizer ở train/inference; đo coverage trên dữ liệu thực.

</details>

### Bài 9 — Intrinsic và extrinsic evaluation

Word analogy accuracy cao có bảo đảm embedding tốt cho phân loại cảm xúc không? Vì sao cần cả hai nhóm đánh giá?

<details>
<summary>Đáp án bài 9</summary>

Không. Analogy kiểm tra một số quan hệ hình học trong vocabulary, còn sentiment classification phụ thuộc tín hiệu và cấu trúc riêng của task. Intrinsic giúp phân tích vector; extrinsic đo giá trị trên nhiệm vụ thực tế.

</details>

### Bài 10 — Thiết kế benchmark

Đề xuất một protocol so sánh CBOW, Skip-gram và GloVe cho phân loại văn bản tiếng Việt. Nêu ít nhất bốn yếu tố phải giữ cố định và ba metric cần báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Giữ cố định corpus train, sentence segmentation, word segmentation/tokenizer, normalization, vocabulary policy, embedding dimension, downstream classifier, data split và tuning budget. Báo macro-F1/accuracy trên test, token/type coverage hoặc OOV rate, thời gian train và memory; có thể thêm intrinsic similarity/nearest-neighbor audit. Chọn hyperparameters trên validation, không dùng test để điều chỉnh.

</details>

## 23. Checklist khi sử dụng Word2Vec/GloVe

- [ ] Đã xác định đơn vị token và quy tắc word segmentation phù hợp ngôn ngữ.
- [ ] Đã chuẩn hóa Unicode, chữ hoa/thường và dấu câu nhất quán.
- [ ] Đã kiểm tra phân bố tần suất và chọn min_count có chủ đích.
- [ ] Đã giữ ranh giới câu/tài liệu khi tạo context windows.
- [ ] Đã chọn CBOW hay Skip-gram theo mục tiêu và ngân sách.
- [ ] Nếu dùng negative sampling, đã ghi K và noise distribution.
- [ ] Nếu dùng GloVe, đã ghi cách tạo co-occurrence matrix, distance weighting, x_max và alpha.
- [ ] Đã lưu vocabulary mapping cùng embedding matrix.
- [ ] Đã đo token coverage và OOV trên validation/test.
- [ ] Đã kiểm tra nearest neighbors, similarity và bias.
- [ ] Đã phân biệt static embedding với contextual embedding.
- [ ] Đã đánh giá intrinsic và extrinsic theo mục tiêu.
- [ ] Đã so sánh freeze và fine-tune embeddings nếu phù hợp.
- [ ] Đã lưu tokenizer, config, corpus version, seed và checkpoint.

## 24. Ghi nhớ cốt lõi

**Word2Vec** học vector từ nhiệm vụ dự đoán từ trong ngữ cảnh: CBOW dự đoán từ trung tâm từ context, còn Skip-gram dự đoán context từ từ trung tâm. Negative sampling làm giảm chi phí bằng cách phân biệt cặp thật với các cặp nhiễu; hierarchical softmax thay softmax phẳng bằng đường đi trong cây.

**GloVe** khai thác thống kê đồng xuất hiện toàn cục và học word/context vectors sao cho tích vô hướng cùng bias giải thích log co-occurrence có trọng số. Hai phương pháp có tín hiệu huấn luyện khác nhau nhưng đều tạo **embedding tĩnh**.

Embedding tĩnh gọn, dễ tra cứu và có thể là baseline mạnh với chi phí thấp. Tuy nhiên, một từ chỉ có một vector, nên mô hình khó tách nghĩa theo câu, không trực tiếp biểu diễn thứ tự, gặp OOV và kế thừa bias của corpus. Với **AI_DEEP_LEARNING**, hãy chọn Word2Vec, GloVe, subword hoặc contextual embeddings dựa trên tokenizer, domain, coverage, metric downstream và ngân sách triển khai; không đánh giá chất lượng chỉ bằng một vài từ gần nhất hay một benchmark analogy.
