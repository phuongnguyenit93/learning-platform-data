# Kết hợp đặc trưng văn bản với mô hình phân loại hoặc truy hồi cổ điển

Trong mô-đun **AI_MACHINE_LEARNING**, dữ liệu thực tế thường chứa văn bản như tiêu đề, mô tả sản phẩm, nội dung yêu cầu hỗ trợ, phản hồi khách hàng, ghi chú kỹ thuật hoặc tài liệu nghiệp vụ. Văn bản mang nhiều tín hiệu về chủ đề, ý định, thực thể và ngữ cảnh, nhưng các mô hình học máy cổ điển thường cần biểu diễn số để xử lý. Ta có thể biến văn bản thành đặc trưng thưa bằng Bag of Words, n-gram và TF-IDF, sau đó kết hợp chúng với mô hình phân loại hoặc hệ thống truy hồi.

Trong nhiều bài toán, văn bản cũng không đứng một mình. Một yêu cầu hỗ trợ có thể có tiêu đề, nội dung, kênh tiếp nhận, loại sản phẩm, mức ưu tiên và thời điểm tạo. Một tài liệu có thể có tiêu đề, phần thân, tác giả, ngôn ngữ, danh mục và ngày phát hành. Kết hợp các nguồn thông tin này có thể cải thiện dự đoán hoặc thứ hạng, nhưng cần bảo đảm từng đặc trưng có ý nghĩa nhất quán, có sẵn tại thời điểm sử dụng và không làm rò rỉ nhãn.

Bài thuộc chương **Đặc trưng theo miền**, tập trung vào cách kết hợp đặc trưng văn bản với mô hình phân loại hoặc truy hồi cổ điển. Người học sẽ xây dựng biểu diễn văn bản, kết hợp với dữ liệu có cấu trúc, chọn mô hình phù hợp, đánh giá theo đúng mục tiêu và thiết kế pipeline có thể tái lập.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích cách Bag of Words, n-gram và TF-IDF biến văn bản thành vectơ số.
2. Chọn cách chuẩn hóa và tách từ phù hợp với ngôn ngữ, miền nghiệp vụ và mục tiêu.
3. Kết hợp TF-IDF với đặc trưng số, danh mục và metadata bằng pipeline.
4. Chọn mô hình phân loại cổ điển phù hợp với ma trận văn bản thưa.
5. Phân biệt phân loại văn bản với truy hồi tài liệu và xếp hạng kết quả.
6. Xây dựng baseline truy hồi bằng TF-IDF/cosine similarity hoặc BM25.
7. Kết hợp điểm văn bản với điều kiện metadata hoặc đặc trưng truy hồi mà không làm sai thứ tự ưu tiên.
8. Thiết kế cách chia dữ liệu, metric và kiểm thử để tránh leakage.
9. Theo dõi chất lượng khi vocabulary, nguồn văn bản hoặc miền dữ liệu thay đổi.

## 2. Từ văn bản thô đến đặc trưng số

Mô hình cổ điển không trực tiếp hiểu câu chữ như con người. Ta cần ánh xạ mỗi tài liệu hoặc đoạn văn thành một vectơ:

\[
d \longrightarrow \mathbf{x}_d\in\mathbb{R}^{V},
\]

trong đó \(V\) là số chiều của từ điển đặc trưng được xây dựng từ dữ liệu huấn luyện hoặc kho tài liệu được phép lập chỉ mục.

Ví dụ, với từ điển gồm ba token `máy`, `lỗi`, `nhiệt_độ`, tài liệu “máy lỗi nhiệt độ cao” có thể được biểu diễn bằng vectơ đếm:

\[
\mathbf{x}_d=[1,1,1].
\]

Cách biểu diễn này bỏ qua phần lớn cấu trúc cú pháp và thứ tự dài của câu. Tuy vậy, nó có ưu điểm là đơn giản, nhanh, dễ kiểm tra và thường rất hiệu quả với bài toán phân loại chủ đề, định tuyến yêu cầu, lọc thư rác hoặc truy hồi văn bản có từ khóa rõ ràng.

### 2.1. Bag of Words (BoW)

Bag of Words biểu diễn văn bản bằng số lần xuất hiện của mỗi token:

\[
x_{d,t}=\operatorname{count}(t,d).
\]

Ví dụ:

| Văn bản | máy | lỗi | nhiệt_độ | mạng |
|---|---:|---:|---:|---:|
| máy lỗi nhiệt_độ cao | 1 | 1 | 1 | 0 |
| lỗi mạng máy chủ | 1 | 1 | 0 | 1 |
| máy hoạt động bình thường | 1 | 0 | 0 | 0 |

BoW giữ lại sự hiện diện và tần suất token nhưng không hiểu đầy đủ thứ tự từ. Hai câu “máy không lỗi” và “máy lỗi” có thể có vectơ rất giống nhau nếu chỉ đếm token, dù ý nghĩa trái ngược. Có thể bổ sung n-gram để giữ một phần ngữ cảnh cục bộ.

### 2.2. N-gram

N-gram là chuỗi gồm \(n\) token liên tiếp:

- Unigram: từng token riêng;
- Bigram: cặp token liên tiếp;
- Trigram: bộ ba token liên tiếp.

Với câu “không thể đăng nhập”, unigram gồm “không”, “thể”, “đăng”, “nhập”; bigram có “không thể”, “thể đăng”, “đăng nhập”. Bigram giúp giữ một số cụm có ý nghĩa và cụm phủ định.

Tăng phạm vi n-gram có thể cải thiện khả năng nhận diện cụm từ, nhưng cũng làm từ điển lớn hơn, đặc trưng thưa hơn và tăng nguy cơ mô hình ghi nhớ cụm hiếm. Hãy chọn n-gram bằng validation thay vì mặc định càng dài càng tốt.

### 2.3. TF-IDF

TF-IDF giảm trọng số các token xuất hiện ở hầu hết tài liệu và tăng trọng số tương đối cho token có tính phân biệt.

Một cách định nghĩa phổ biến:

\[
\operatorname{tfidf}(t,d)
=\operatorname{tf}(t,d)\times \operatorname{idf}(t),
\]

với:

\[
\operatorname{idf}(t)
=\log\left(\frac{1+N}{1+\operatorname{df}(t)}\right)+1.
\]

Trong đó:

- \(N\): số tài liệu trong corpus dùng để fit;
- \(\operatorname{df}(t)\): số tài liệu có chứa token \(t\);
- \(\operatorname{tf}(t,d)\): tần suất token trong tài liệu, có thể được biến đổi hoặc chuẩn hóa.

TF-IDF không phải xác suất token quan trọng và không tự hiểu ngữ nghĩa. Nó là cách tái trọng số dựa trên thống kê xuất hiện. Trong scikit-learn, `TfidfVectorizer` mặc định chuẩn hóa vectơ đầu ra theo L2, nên tích vô hướng giữa hai vectơ đã chuẩn hóa tương đương cosine similarity.

## 3. Chuẩn hóa văn bản theo ngôn ngữ và miền

Tiền xử lý văn bản cần giữ tín hiệu quan trọng của bài toán. Không nên áp dụng một danh sách thao tác cố định cho mọi miền.

### 3.1. Chuẩn hóa cơ bản

Các bước thường cân nhắc:

- Chuẩn hóa Unicode để các chuỗi có cùng ký tự không bị lưu dưới dạng mã tổ hợp khác nhau;
- Chuẩn hóa chữ hoa/thường nếu khác biệt này không mang ý nghĩa;
- Xử lý khoảng trắng, ký tự xuống dòng và HTML;
- Chuẩn hóa URL, email, mã đơn hàng hoặc số điện thoại theo chính sách riêng;
- Giữ hoặc thay thế dấu câu tùy mục tiêu;
- Loại bỏ nội dung trùng lặp hoặc boilerplate theo quy tắc rõ ràng.

Với tiếng Việt, nên giữ dấu vì dấu có thể làm thay đổi nghĩa từ. Không nên bỏ dấu hàng loạt chỉ để giảm số token. Có thể chuẩn hóa Unicode NFC và chữ thường, nhưng cần giữ nguyên bản gốc để truy nguyên và hiển thị kết quả.

### 3.2. Tách từ tiếng Việt

Tiếng Việt có nhiều từ ghép được viết cách nhau bằng dấu cách. Bộ tách token mặc định theo khoảng trắng có thể tách “học máy” thành hai đơn vị “học” và “máy”, dù cụm này biểu đạt một khái niệm.

Có thể sử dụng bộ tách từ tiếng Việt đã được lựa chọn và kiểm tra, sau đó biểu diễn cụm từ bằng token như `học_máy`. Cần lưu phiên bản thư viện, từ điển và cấu hình tách từ vì thay đổi tokenizer có thể làm vocabulary và kết quả mô hình thay đổi.

Nếu không có bộ tách từ phù hợp, có thể bắt đầu bằng word n-gram và char n-gram, sau đó so sánh trên validation. Character n-gram thường hữu ích với lỗi chính tả, biến thể hình thái và mã sản phẩm, nhưng cũng có thể tạo rất nhiều đặc trưng.

### 3.3. Stop words và từ phủ định

Stop words là các từ rất phổ biến có thể ít mang tính phân biệt trong một số tác vụ. Tuy nhiên, loại bỏ máy móc có thể làm mất thông tin quan trọng.

Ví dụ, từ “không” hoặc “chưa” có thể đảo ngược ý nghĩa của câu. Trong phân loại yêu cầu hỗ trợ, “đã thanh toán” và “chưa thanh toán” là hai trạng thái khác nhau. Nếu bỏ từ phủ định, mô hình có thể nhầm lẫn.

Nên xây dựng stop-word list theo miền và kiểm tra tác động bằng validation. Không loại bỏ một từ chỉ vì nó xuất hiện thường xuyên; hãy xét vai trò ngữ nghĩa và mục tiêu.

### 3.4. Mã định danh và token đặc biệt

Mã lỗi, phiên bản phần mềm, model thiết bị hoặc mã sản phẩm đôi khi mang tín hiệu rất mạnh. Nhưng chúng có thể thay đổi theo thời gian hoặc trở thành shortcut.

Có thể chuẩn hóa một phần mã (ví dụ tách tiền tố loại lỗi và số phiên bản) thay vì loại bỏ toàn bộ. Cần kiểm tra liệu mô hình đang học quy luật tổng quát hay chỉ ghi nhớ một mã hiếm xuất hiện trong train.

## 4. Chọn cách biểu diễn văn bản

| Biểu diễn | Giữ lại điều gì? | Điểm mạnh | Giới hạn |
|---|---|---|---|
| BoW count | Số lần token xuất hiện | Đơn giản, dễ giải thích | Không cân nhắc mức phổ biến toàn corpus |
| Binary BoW | Token có/không | Hữu ích khi tần suất lặp ít ý nghĩa | Bỏ mất thông tin tần suất |
| Word TF-IDF | Từ và trọng số tương đối | Baseline mạnh cho nhiều tác vụ văn bản | Nhạy với tokenizer và từ đồng nghĩa |
| Word n-gram TF-IDF | Cụm token liên tiếp | Giữ một phần trật tự cục bộ | Tăng số chiều và độ thưa |
| Character n-gram TF-IDF | Chuỗi ký tự ngắn | Chịu lỗi chính tả và biến thể từ | Có thể học mẫu ký tự không có ý nghĩa |
| BM25 | Tần suất token, độ dài tài liệu và IDF | Baseline truy hồi mạnh | Không phải mô hình phân loại; phụ thuộc tokenization |
| Embedding ngữ nghĩa | Quan hệ ngữ nghĩa trong không gian vector | Có thể tìm nội dung dùng từ khác nhau | Ngoài phạm vi mô hình cổ điển thuần túy của bài này; cần tài nguyên và kiểm soát riêng |

Một baseline thường hữu ích là word TF-IDF với unigram/bigram. Với văn bản ngắn hoặc có nhiều lỗi gõ, có thể bổ sung character n-gram. Không nên mặc định ghép tất cả biểu diễn: cần đo mức cải thiện, chi phí và độ ổn định.

## 5. Kết hợp nhiều trường văn bản

Một bản ghi có thể gồm tiêu đề, mô tả, ghi chú và phản hồi. Không phải trường nào cũng có vai trò như nhau.

Ví dụ với ticket hỗ trợ:

- `title` thường ngắn và tập trung vào vấn đề;
- `description` chứa chi tiết và ngữ cảnh;
- `resolution_note` có thể chứa kết quả xử lý, chỉ được dùng nếu nó có sẵn tại thời điểm dự đoán;
- `product_name` có thể là metadata danh mục, không phải văn bản tự do.

Có thể tạo vector riêng cho tiêu đề và nội dung rồi nối chúng:

\[
\mathbf{x}_{text}
=[\alpha\mathbf{x}_{title};
\beta\mathbf{x}_{body}],
\]

trong đó \(\alpha,\beta\) là trọng số nhóm nếu được lựa chọn bằng validation. Không nên dùng nội dung resolution để phân loại ticket tại thời điểm ticket mới được tạo vì đây là thông tin tương lai.

### 5.1. Vì sao tách trường trước khi nối?

Nếu nối mọi trường thành một chuỗi, ta có thể mất khả năng điều chỉnh trọng số, kiểm soát vocabulary hoặc phân tích lỗi theo trường. Tách riêng giúp:

- Chọn n-gram khác nhau cho title và body;
- Giới hạn số token hoặc vocabulary theo trường;
- Kiểm tra trường nào đóng góp;
- Loại một trường khi nguồn bị lỗi;
- Theo dõi missing rate và drift riêng.

### 5.2. Trọng số trường

Một tiêu đề thường ngắn và cô đọng, trong khi phần thân dài. Nếu nối chuỗi đơn giản, trường dài có thể đóng góp nhiều token hơn. Có thể dùng transformer riêng, hoặc lặp/nhân trọng số theo cách có kiểm soát. Cần thử trên validation vì tăng trọng số title không phải lúc nào cũng tốt.

## 6. Kết hợp văn bản với đặc trưng có cấu trúc

Văn bản thường được bổ sung bằng các biến có cấu trúc:

- Numeric: tuổi tài khoản, số lần liên hệ, số ngày từ lần cập nhật;
- Categorical: kênh, danh mục sản phẩm, khu vực, loại thiết bị;
- Boolean: có tệp đính kèm, có mã lỗi, có hợp đồng;
- Temporal: giờ tiếp nhận, ngày trong tuần, thời gian từ sự kiện;
- Metadata: nguồn tài liệu, ngôn ngữ, phiên bản hoặc loại nội dung.

Có hai hướng kết hợp chính.

### 6.1. Early fusion – nối đặc trưng trước khi học

Biến văn bản thành TF-IDF, mã hóa danh mục, chuẩn hóa biến số rồi nối các ma trận thành một đầu vào chung:

\[
\mathbf{x}
=[\mathbf{x}_{text};
\mathbf{x}_{numeric};
\mathbf{x}_{categorical}].
\]

Sau đó huấn luyện một mô hình như Logistic Regression, Linear SVM hoặc Naive Bayes phù hợp với loại đặc trưng.

Ưu điểm:

- Mô hình học tương quan giữa tín hiệu văn bản và metadata;
- Một pipeline thống nhất cho huấn luyện và dự đoán;
- Dễ thực hiện với `ColumnTransformer` và `Pipeline`.

Giới hạn:

- Số chiều có thể rất lớn;
- Thang đo giữa nhóm đặc trưng khác nhau;
- Metadata có thể tạo shortcut;
- Dữ liệu thiếu hoặc nguồn chậm có thể làm pipeline không ổn định.

### 6.2. Late fusion – kết hợp điểm hoặc kết quả

Huấn luyện riêng một bộ phân loại văn bản và một mô hình dùng metadata, sau đó kết hợp điểm:

\[
s(d)=\alpha s_{text}(d)+\beta s_{meta}(d).
\]

Cách này hữu ích khi hai nguồn được cập nhật độc lập, hoặc cần thay thế một nhánh khi nguồn bị lỗi. Tuy nhiên, các điểm có thể khác thang đo và độ calibration. Cần chuẩn hóa/calibrate trên validation hoặc dùng một mô hình kết hợp đã học.

Với truy hồi, có thể kết hợp thứ hạng từ nhiều bộ truy hồi bằng Reciprocal Rank Fusion (RRF), tránh cộng trực tiếp hai điểm số không cùng thang đo.

### 6.3. Đặc trưng metadata có thể tạo shortcut

Ví dụ, trong dữ liệu ticket, một nhóm sản phẩm có tỷ lệ ticket nghiêm trọng cao vì chỉ nhóm đó được đội chuyên gia ghi nhận. Mô hình có thể dự đoán nhãn dựa trên tên nhóm sản phẩm thay vì nội dung lỗi.

Kiểm tra bằng:

- Baseline chỉ metadata;
- Baseline chỉ văn bản;
- Mô hình kết hợp;
- Đánh giá theo sản phẩm, nguồn và thời gian;
- Ablation theo nhóm đặc trưng;
- Kiểm tra thời điểm metadata có sẵn.

Nếu metadata chỉ có sau khi ticket được phân loại, đó là leakage chứ không phải feature hợp lệ.

## 7. Mô hình phân loại văn bản cổ điển

### 7.1. Multinomial Naive Bayes

Multinomial Naive Bayes mô hình hóa tần suất token theo lớp. Đây là baseline nhanh, phù hợp với đặc trưng BoW hoặc TF-IDF không âm trong nhiều bài toán phân loại văn bản.

Ưu điểm:

- Huấn luyện nhanh;
- Hoạt động tốt với ma trận thưa và số chiều lớn;
- Dễ tạo baseline;
- Có thể xử lý nhiều lớp.

Giới hạn:

- Giả định độc lập có điều kiện giữa các đặc trưng token;
- Có thể kém khi quan hệ giữa từ và ngữ cảnh quan trọng;
- Cần đặc trưng không âm; không dùng trực tiếp với biến đã chuẩn hóa có giá trị âm nếu không điều chỉnh mô hình/biểu diễn.

### 7.2. Logistic Regression

Logistic Regression dùng tổ hợp tuyến tính của đặc trưng để ước lượng xác suất lớp:

\[
P(Y=1\mid \mathbf{x})
=\frac{1}{1+\exp[-(\beta_0+\boldsymbol{\beta}^{\top}\mathbf{x})]}.
\]

Với TF-IDF thưa, Logistic Regression thường là baseline mạnh, hỗ trợ regularization và có thể trả xác suất. Cần chọn C, class weight và ngưỡng phân loại trên validation. Xác suất đầu ra không mặc nhiên được calibration tốt; có thể kiểm tra reliability curve và hiệu chỉnh nếu cần.

### 7.3. Linear Support Vector Machine

Linear SVM tìm siêu phẳng phân tách các lớp với biên lớn. Nó thường phù hợp với không gian văn bản nhiều chiều, thưa và có nhiều đặc trưng.

Ưu điểm:

- Hiệu quả với TF-IDF;
- Thường hoạt động tốt khi số chiều lớn;
- Có thể dùng regularization để kiểm soát độ phức tạp.

Giới hạn:

- `LinearSVC` không trực tiếp cung cấp xác suất đã calibration;
- Cần chọn C và class weight;
- Điểm decision function không phải xác suất.

Nếu cần xác suất, có thể dùng Logistic Regression hoặc hiệu chỉnh mô hình bằng quy trình calibration riêng, chỉ fit trên dữ liệu validation/calibration hợp lệ.

### 7.4. SGDClassifier

SGDClassifier huấn luyện mô hình tuyến tính bằng stochastic gradient descent, có thể phù hợp với tập dữ liệu rất lớn hoặc cập nhật theo lô. Kết quả phụ thuộc learning rate, regularization, số vòng lặp và cách xáo trộn dữ liệu. Cần theo dõi hội tụ và so sánh với baseline đơn giản.

### 7.5. Chọn mô hình ban đầu

| Tình huống | Baseline nên thử |
|---|---|
| Phân loại chủ đề, dữ liệu vừa | TF-IDF + Logistic Regression |
| Văn bản nhiều chiều, cần mô hình tuyến tính mạnh | TF-IDF + Linear SVM |
| Cần baseline rất nhanh | Count/TF-IDF + Multinomial Naive Bayes |
| Dữ liệu lớn, cập nhật theo lô | TF-IDF + SGDClassifier |
| Có cả văn bản và metadata | ColumnTransformer + Logistic Regression/Linear SVM |

Không có mô hình thắng trong mọi bộ dữ liệu. So sánh trên cùng split, metric, cách tiền xử lý và ngân sách.

## 8. Truy hồi văn bản bằng TF-IDF và cosine similarity

Phân loại trả lời câu hỏi “tài liệu thuộc lớp nào?”. Truy hồi trả lời “tài liệu nào liên quan nhất với truy vấn này?”. Trong truy hồi, ta thường xếp hạng nhiều tài liệu theo độ phù hợp.

Với vectơ TF-IDF đã chuẩn hóa L2, cosine similarity giữa truy vấn \(q\) và tài liệu \(d\) là:

\[
\operatorname{cos}(q,d)
=\frac{\mathbf{x}_q^\top\mathbf{x}_d}
{\|\mathbf{x}_q\|_2\|\mathbf{x}_d\|_2}.
\]

Nếu cả hai vectơ đã chuẩn hóa L2, cosine similarity chính là tích vô hướng. Điểm cao biểu thị sự trùng khớp về token có trọng số, không đảm bảo hai nội dung đồng nghĩa về ngữ nghĩa.

### 8.1. Quy trình truy hồi cơ bản

1. Chuẩn hóa và tách từ corpus tài liệu;
2. Fit TF-IDF vectorizer trên corpus được phép lập chỉ mục;
3. Biến từng tài liệu thành sparse vector;
4. Biến truy vấn bằng cùng vectorizer;
5. Tính cosine similarity giữa truy vấn và tài liệu;
6. Áp dụng bộ lọc metadata bắt buộc;
7. Sắp xếp điểm giảm dần và trả top-k tài liệu.

Với corpus lớn, không cần tạo ma trận dense. Giữ ma trận sparse và dùng phép nhân sparse để tính điểm.

### 8.2. BM25

BM25 là hàm xếp hạng dựa trên tần suất term, độ hiếm của term và độ dài tài liệu. Một dạng phổ biến:

\[
\operatorname{BM25}(q,d)=
\sum_{t\in q}
\operatorname{IDF}(t)
\frac{f(t,d)(k_1+1)}
{f(t,d)+k_1\left(1-b+b\frac{|d|}{\operatorname{avgdl}}\right)}.
\]

Trong đó:

- \(f(t,d)\): số lần term xuất hiện trong tài liệu;
- \(|d|\): độ dài tài liệu;
- \(\operatorname{avgdl}\): độ dài trung bình corpus;
- \(k_1,b\): tham số điều chỉnh bão hòa tần suất và chuẩn hóa độ dài.

BM25 thường là baseline rất mạnh cho truy hồi từ khóa. Nó xử lý việc tài liệu dài có nhiều cơ hội chứa term hơn, nhưng vẫn phụ thuộc cách token hóa và không hiểu từ đồng nghĩa nếu không có mở rộng truy vấn.

### 8.3. Khi nào dùng TF-IDF, khi nào dùng BM25?

| Tiêu chí | TF-IDF + cosine | BM25 |
|---|---|---|
| Biểu diễn | Vectơ trọng số được chuẩn hóa | Hàm điểm theo term |
| Chuẩn hóa độ dài | Qua chuẩn hóa vectơ | Qua thành phần độ dài tài liệu |
| Tần suất lặp | Tùy cách tính TF | Có bão hòa qua \(k_1\) |
| Dễ triển khai bằng scikit-learn | Có sẵn | Thường dùng thư viện truy hồi riêng hoặc hệ thống search |
| Dùng làm baseline | Phân loại và truy hồi | Truy hồi/xếp hạng |

Hãy thử cả hai trên bộ truy vấn có nhãn liên quan nếu chất lượng truy hồi quan trọng. Không so sánh điểm số thô BM25 và cosine như thể chúng cùng thang đo.

## 9. Kết hợp truy hồi văn bản với metadata

Trong hệ thống tìm kiếm tài liệu, điểm văn bản chỉ là một phần của mức phù hợp. Metadata có thể xác định tài liệu có được phép hiển thị, có đúng loại nội dung, đúng ngôn ngữ hoặc còn hiệu lực hay không.

### 9.1. Bộ lọc cứng và tín hiệu xếp hạng mềm

Cần phân biệt:

- **Bộ lọc cứng:** quyền truy cập, tenant, trạng thái đã xóa, phạm vi pháp lý, loại tài liệu bắt buộc, ngôn ngữ bắt buộc. Tài liệu không thỏa điều kiện phải bị loại trước khi trả kết quả.
- **Tín hiệu xếp hạng mềm:** mức khớp danh mục, độ mới, độ phổ biến, mức ưu tiên hoặc chất lượng nguồn. Các tín hiệu này có thể ảnh hưởng thứ hạng sau khi đã qua bộ lọc cứng.

Không đưa quyền truy cập thành một điểm cộng/trừ nhỏ. Tài liệu không có quyền xem phải không xuất hiện trong kết quả, kể cả khi điểm văn bản rất cao.

### 9.2. Kết hợp điểm số

Một điểm kết hợp đơn giản:

\[
s(q,d)=\alpha s_{\mathrm{text}}(q,d)
+\beta s_{\mathrm{category}}(q,d)
+\gamma s_{\mathrm{recency}}(d).
\]

Các thành phần cần được chuẩn hóa hoặc hiệu chỉnh trên validation. Ví dụ, cosine similarity thường nằm trong khoảng hẹp, còn điểm BM25 có thể có thang đo phụ thuộc truy vấn và corpus. Cộng trực tiếp điểm không cùng thang đo có thể khiến một thành phần lấn át phần còn lại.

Một lựa chọn khác là Reciprocal Rank Fusion:

\[
\operatorname{RRF}(d)
=\sum_{m=1}^{M}\frac{1}{k+\operatorname{rank}_m(d)}.
\]

RRF kết hợp vị trí xếp hạng từ nhiều hệ thống, giảm phụ thuộc vào thang đo điểm gốc. Tham số \(k\) điều chỉnh mức ảnh hưởng của thứ hạng; nếu có trọng số cho từng nguồn, cần chọn trên validation.

### 9.3. Reranking bằng mô hình cổ điển

Có thể dùng bộ truy hồi văn bản để tạo một tập ứng viên top-N, sau đó xây dựng đặc trưng cho từng cặp truy vấn–tài liệu:

- BM25 score;
- TF-IDF cosine;
- Số term truy vấn khớp tiêu đề;
- Tỷ lệ token truy vấn được tìm thấy;
- Khớp danh mục/ngôn ngữ;
- Độ mới;
- Chất lượng hoặc độ tin cậy nguồn;
- Các cờ nghiệp vụ được phép dùng.

Sau đó huấn luyện Logistic Regression hoặc mô hình tuyến tính để ước lượng mức liên quan, rồi xếp hạng theo điểm. Nếu nhãn chỉ là có/không liên quan, đây là pointwise classification trên cặp query-document; nếu có mức độ liên quan, cần thiết kế mục tiêu và metric ranking tương ứng.

Khi tạo cặp âm, cần lấy mẫu có chủ đích. Một tài liệu không được click không nhất thiết là không liên quan: người dùng có thể chưa nhìn thấy nó. Ghi nhận vị trí hiển thị, tập ứng viên và chính sách lấy mẫu để tránh gán nhãn âm sai.

## 10. Ví dụ Python: kết hợp văn bản và metadata cho phân loại

Ví dụ dùng dữ liệu ticket hỗ trợ. Giả sử DataFrame có:

- `title_segmented` và `body_segmented`: văn bản tiếng Việt đã chuẩn hóa và tách từ;
- `days_open` và `customer_tickets_30d`: đặc trưng số có sẵn tại thời điểm phân loại;
- `channel` và `product_type`: danh mục;
- `label`: nhãn cần dự đoán.

Pipeline dùng TF-IDF riêng cho tiêu đề và phần thân, điền thiếu/chuẩn hóa biến số, one-hot danh mục, sau đó huấn luyện Logistic Regression.

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer

title_features = TfidfVectorizer(
    ngram_range=(1, 2),
    min_df=2,
    sublinear_tf=True,
    max_features=30000,
)

body_features = TfidfVectorizer(
    ngram_range=(1, 2),
    min_df=3,
    max_df=0.98,
    sublinear_tf=True,
    max_features=100000,
)

numeric_features = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_features = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(
    transformers=[
        ("title", title_features, "title_segmented"),
        ("body", body_features, "body_segmented"),
        ("numeric", numeric_features, ["days_open", "customer_tickets_30d"]),
        ("categorical", categorical_features, ["channel", "product_type"]),
    ],
    sparse_threshold=0.3,
)

classifier = Pipeline([
    ("features", preprocessor),
    ("model", LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
        C=1.0,
    )),
])

# X_train, y_train va X_valid da duoc chia theo quy tac du an.
# Gia tri van ban thieu duoc thay bang chuoi rong theo quy tac co dinh.
X_train = X_train.copy()
X_valid = X_valid.copy()
for column in ["title_segmented", "body_segmented"]:
    X_train[column] = X_train[column].fillna("")
    X_valid[column] = X_valid[column].fillna("")

classifier.fit(X_train, y_train)
valid_prediction = classifier.predict(X_valid)
valid_probability = classifier.predict_proba(X_valid)
```

Các lưu ý quan trọng:

- Các cột văn bản trong ví dụ đã được chuẩn hóa và tách từ trước; bộ tách từ phải có phiên bản và quy tắc cố định.
- TfidfVectorizer fit vocabulary và IDF trên train; validation/test chỉ được transform.
- Numeric imputer và scaler cũng chỉ fit trên train.
- OneHotEncoder xử lý danh mục mới bằng ignore; cần theo dõi unknown rate riêng vì mô hình không có hệ số riêng cho danh mục chưa thấy.
- `class_weight="balanced"` chỉ là một lựa chọn cho dữ liệu lệch lớp; cần so sánh với baseline và kiểm tra precision/recall theo chi phí.
- Nếu cần xác suất đáng tin cậy, hãy đánh giá calibration; không mặc định xác suất Logistic Regression đã phù hợp với mọi miền.
- `sparse_threshold` điều khiển cách ColumnTransformer kết hợp đầu ra; ma trận văn bản lớn thường được giữ dạng sparse.

### 10.1. Đánh giá mô hình phân loại

Có thể dùng:

```python
from sklearn.metrics import classification_report, confusion_matrix, f1_score

print(classification_report(y_valid, valid_prediction))
print(confusion_matrix(y_valid, valid_prediction))
print("Macro F1:", f1_score(y_valid, valid_prediction, average="macro"))
```

Nếu lớp hiếm quan trọng, báo cáo precision, recall, F1 theo lớp và PR-AUC từ điểm xác suất/decision score. Chọn ngưỡng phân loại trên validation theo chi phí nghiệp vụ; không dùng test để điều chỉnh threshold.

## 11. Ví dụ Python: truy hồi bằng TF-IDF và cosine similarity

Giả sử `documents` là DataFrame có cột `text_segmented` và metadata `language`. Corpus được sắp xếp theo thứ tự cố định và chỉ chứa tài liệu được phép lập chỉ mục tại thời điểm truy vấn.

```python
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

documents = documents.reset_index(drop=True)

vectorizer = TfidfVectorizer(
    ngram_range=(1, 2),
    min_df=1,
    sublinear_tf=True,
    norm="l2",
)

document_matrix = vectorizer.fit_transform(
    documents["text_segmented"].fillna("")
)

def retrieve(query_segmented, language, top_k=10):
    query_vector = vectorizer.transform([query_segmented])
    scores = (query_vector @ document_matrix.T).toarray().ravel()

    # Loc cứng theo ngôn ngữ trước khi xep hang.
    eligible = np.flatnonzero(
        documents["language"].eq(language).to_numpy()
    )
    if len(eligible) == 0:
        return documents.iloc[[]].copy()

    ranked_local = np.argsort(scores[eligible])[::-1][:top_k]
    ranked_indices = eligible[ranked_local]

    result = documents.iloc[ranked_indices].copy()
    result["text_score"] = scores[ranked_indices]
    return result

results = retrieve(
    query_segmented="lỗi đăng nhập tài khoản",
    language="vi",
    top_k=5,
)
print(results[["text_score", "text_segmented"]])
```

Ở đây, tài liệu được lọc theo ngôn ngữ trước khi lấy top-k. Trong hệ thống thật, bộ lọc quyền truy cập, tenant, trạng thái tài liệu và thời điểm hiệu lực cũng phải được áp dụng như điều kiện cứng. Không nên chỉ lọc sau khi lấy top-k vì có thể bỏ lỡ tài liệu hợp lệ ở vị trí tiếp theo.

Với corpus lớn, phép nhân sparse có thể được thay bằng inverted index hoặc search engine chuyên dụng. Khi cập nhật corpus, cần cập nhật đồng bộ document ID, metadata, vector và phiên bản index.

### 11.1. Ví dụ BM25

Có thể sử dụng thư viện BM25 cổ điển như `rank_bm25`. Ví dụ giả định tài liệu và truy vấn đã được tách token:

```python
from rank_bm25 import BM25Okapi

tokenized_documents = [
    text.split()
    for text in documents["text_segmented"].fillna("")
]

bm25 = BM25Okapi(
    tokenized_documents,
    k1=1.5,
    b=0.75,
)

query_tokens = "lỗi đăng nhập tài khoản".split()
bm25_scores = bm25.get_scores(query_tokens)

# Loc cứng theo ngôn ngữ trước khi xep hang.
eligible = np.flatnonzero(
    documents["language"].eq("vi").to_numpy()
)
ranked_local = np.argsort(bm25_scores[eligible])[::-1][:10]
top_indices = eligible[ranked_local]
top_documents = documents.iloc[top_indices].copy()
top_documents["bm25_score"] = bm25_scores[top_indices]
```

Ví dụ chỉ minh họa việc tính điểm và xếp hạng. Cần áp dụng cùng các bộ lọc cứng như quyền truy cập và ngôn ngữ trước khi trả kết quả. Trong môi trường có truy vấn lặp lại và corpus lớn, nên dùng inverted index để tránh tính lại điểm cho mọi tài liệu.

## 12. Đánh giá phân loại và truy hồi

Hai bài toán cần cách đánh giá khác nhau. Không dùng accuracy để đánh giá hệ thống truy hồi và không dùng Recall@10 để thay thế metric phân loại.

### 12.1. Phân loại văn bản

Các metric thường dùng:

- Accuracy khi các lớp tương đối cân bằng và chi phí sai lầm tương tự;
- Precision và recall theo từng lớp;
- Macro F1 khi cần coi trọng lớp nhỏ;
- Weighted F1 khi muốn phản ánh tỷ trọng lớp;
- PR-AUC cho lớp dương hiếm;
- Log loss/Brier score và calibration khi cần xác suất.

Nên báo cáo confusion matrix và các trường hợp mô hình nhầm lẫn. Với định tuyến ticket, nhầm giữa hai đội xử lý có thể có chi phí khác nhau; metric nên phản ánh hậu quả nghiệp vụ.

### 12.2. Truy hồi và xếp hạng

Một bộ truy hồi cần tập truy vấn, corpus và nhãn liên quan. Các metric phổ biến:

| Metric | Ý nghĩa |
|---|---|
| Precision@k | Tỷ lệ tài liệu liên quan trong top-k |
| Recall@k | Tỷ lệ tài liệu liên quan được tìm thấy trong top-k |
| MRR | Nghịch đảo thứ hạng của kết quả liên quan đầu tiên, lấy trung bình |
| MAP | Trung bình precision tại các vị trí có kết quả liên quan |
| nDCG@k | Đánh giá chất lượng thứ hạng có xét mức độ liên quan và vị trí |

Nếu nhãn liên quan có nhiều mức (không liên quan, liên quan một phần, rất liên quan), nDCG thường hữu ích vì tận dụng mức độ liên quan. Nếu chỉ cần tìm một tài liệu giải quyết vấn đề, MRR có thể phản ánh mục tiêu tốt hơn.

### 12.3. Chia dữ liệu cho truy hồi

Không chia ngẫu nhiên từng cặp query-document nếu cùng một truy vấn, phiên người dùng hoặc tài liệu gần trùng xuất hiện ở cả train và test. Cần xác định đơn vị đánh giá:

- Chia theo query hoặc search session;
- Chia theo người dùng nếu cần đánh giá người dùng mới;
- Chia theo thời gian nếu corpus thay đổi theo thời gian;
- Giữ tài liệu mới hoặc nguồn mới cho test nếu mục tiêu là chuyển miền.

Với retrieval, corpus lập chỉ mục ở thời điểm đánh giá phải phản ánh đúng tài liệu có thể truy cập lúc đó. Không để tài liệu được phát hành sau thời điểm truy vấn lọt vào index của một thí nghiệm giả lập lịch sử.

### 12.4. Đánh giá theo nhóm và miền

Báo cáo riêng theo ngôn ngữ, loại tài liệu, nguồn, nhóm sản phẩm hoặc thời kỳ. Một hệ thống có Recall@10 tốt tổng thể vẫn có thể thất bại với truy vấn tiếng Việt có dấu, mã lỗi hiếm hoặc tài liệu rất ngắn.

Cần kiểm tra số lượng query và tài liệu liên quan ở mỗi nhóm; metric trên một nhóm quá nhỏ có bất định lớn.

## 13. Chống leakage và quản lý phiên bản

Leakage trong bài toán văn bản thường khó nhận ra vì nội dung có thể chứa dấu hiệu được tạo sau nhãn hoặc các bản sao gần giống nhau.

### 13.1. Những nguồn leakage thường gặp

| Nguồn leakage | Ví dụ | Cách phòng tránh |
|---|---|---|
| Nội dung sau sự kiện | Resolution note dùng để dự đoán đội xử lý lúc ticket mới tạo | Chỉ dùng trường có sẵn tại thời điểm dự đoán |
| Trùng lặp văn bản | Bản sao cùng bài viết nằm ở train và test | Khử trùng hoặc chia theo nhóm tài liệu gốc |
| Template theo nhãn | Mẫu email khác nhau theo kết quả xử lý | Kiểm tra nguồn template và thời điểm tạo |
| ID/metadata proxy | Mã đội xử lý đã chứa nhãn đích | Loại hoặc đánh giá lại tính hợp lệ |
| Vocabulary/IDF | Fit vectorizer trên toàn bộ train+test | Fit trong train/fold; corpus index phải đúng phạm vi thời gian |
| Chọn từ khóa | Chọn token theo tương quan nhãn trên toàn dữ liệu | Thực hiện bên trong train/fold |
| Negative sampling | Gán tất cả tài liệu chưa click là không liên quan | Ghi nhận impression và chính sách lấy mẫu âm |
| Click bias | Tài liệu đứng đầu được click nhiều hơn do vị trí | Đánh giá có kiểm soát vị trí hoặc dùng dữ liệu relevance được gán nhãn |

### 13.2. Pipeline phải học vocabulary đúng phạm vi

TF-IDF vectorizer học vocabulary và IDF từ dữ liệu fit. Nếu fit trên toàn bộ tập trước khi chia, thống kê của validation/test đã ảnh hưởng tới biểu diễn. Đặt vectorizer bên trong Pipeline hoặc ColumnTransformer để mỗi fold chỉ học từ phần train của fold.

Trong hệ thống truy hồi, corpus tài liệu là đầu vào của index. Có thể fit vectorizer trên corpus được phép tìm kiếm tại thời điểm triển khai; nhưng trong đánh giá lịch sử theo thời gian, không được dùng tài liệu tương lai để tạo vocabulary/IDF cho mốc quá khứ.

### 13.3. Phiên bản hóa

Nên lưu:

- Phiên bản corpus và document ID;
- Quy tắc chuẩn hóa, tokenizer và từ điển;
- Vocabulary, IDF hoặc cấu hình BM25;
- Danh sách trường văn bản và metadata;
- Phiên bản mô hình và siêu tham số;
- Bộ lọc quyền truy cập và chính sách xếp hạng;
- Split/query set và nhãn relevance;
- Metric, ngày đánh giá và điều kiện môi trường.

Khi tokenizer hoặc corpus thay đổi, kết quả truy hồi có thể thay đổi dù thuật toán không đổi. Cần quản lý phiên bản index và mô hình cùng nhau.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Bỏ dấu tiếng Việt hàng loạt | Gộp các từ có nghĩa khác nhau | Giữ Unicode/dấu trừ khi có lý do và đánh giá rõ |
| Loại từ phủ định khỏi stop words | Đảo nghĩa câu hoặc mất tín hiệu | Kiểm tra danh sách stop words theo miền |
| Dùng tokenizer mặc định cho tiếng Việt mà không kiểm tra | Mất cụm từ ghép và giảm chất lượng | Tách từ phù hợp hoặc so sánh word/char n-gram |
| Nối mọi trường văn bản tùy tiện | Trường dài lấn át trường ngắn | Vector hóa riêng và đánh giá trọng số |
| Fit TF-IDF trên toàn bộ dữ liệu | Leakage vocabulary/IDF | Fit trong train/fold hoặc corpus index hợp lệ |
| Dùng accuracy cho lớp hiếm | Che giấu recall thấp | Báo cáo metric theo lớp và PR-AUC |
| Cộng thẳng BM25 với cosine | Thang điểm khác nhau làm lệch thứ hạng | Chuẩn hóa/calibrate hoặc dùng rank fusion |
| Dùng metadata quyền truy cập như điểm mềm | Có thể lộ tài liệu không được phép | Áp dụng permission filter cứng |
| Xem tài liệu không click là âm | Nhãn relevance nhiễu do exposure bias | Lưu impression và thiết kế negative sampling |
| Đánh giá random query-document pairs | Rò rỉ query/session hoặc tài liệu gần trùng | Chia theo query, session, nhóm hoặc thời gian |

## 15. Bài tập tự luyện

### Bài 1 – Chọn biểu diễn văn bản

Một hệ thống phân loại yêu cầu hỗ trợ tiếng Việt có các câu ngắn, nhiều lỗi gõ và nhiều cụm như “không đăng nhập được”, “mất kết nối mạng”, “không nhận OTP”.

1. So sánh BoW, word n-gram TF-IDF và character n-gram TF-IDF.
2. Vì sao cần giữ từ phủ định “không”?
3. Đề xuất cách tách từ và chuẩn hóa Unicode.
4. Thiết kế một phép so sánh để biết char n-gram có thực sự cải thiện kết quả.

### Bài 2 – Kết hợp văn bản và metadata

Một ticket có tiêu đề, nội dung, kênh tiếp nhận, loại sản phẩm và số ticket của khách hàng trong 30 ngày.

1. Chọn trường nào là văn bản, numeric và categorical.
2. Viết sơ đồ pipeline kết hợp TF-IDF và OneHotEncoder/StandardScaler.
3. Nêu một trường có nguy cơ leakage nếu chỉ xuất hiện sau khi ticket được xử lý.
4. Đề xuất baseline chỉ văn bản, chỉ metadata và mô hình kết hợp để đo giá trị tăng thêm.

### Bài 3 – Phân loại hay truy hồi?

Một cổng tài liệu cần trả lời truy vấn bằng cách tìm các tài liệu hướng dẫn liên quan nhất. Mỗi truy vấn có thể có nhiều tài liệu phù hợp và mức độ phù hợp khác nhau.

1. Vì sao đây là bài toán truy hồi/xếp hạng thay vì phân loại tài liệu vào một nhãn duy nhất?
2. Đề xuất baseline TF-IDF cosine và BM25.
3. Chọn ba metric ranking phù hợp và giải thích.
4. Nếu tài liệu chỉ được phép hiển thị cho một nhóm người dùng, áp dụng điều kiện đó ở bước nào?

### Bài 4 – Kết hợp nhiều nguồn điểm

Một hệ thống có hai bộ truy hồi: BM25 và TF-IDF cosine. BM25 có điểm từ 0 đến 18, cosine từ 0 đến 1. Một tài liệu có BM25 cao nhưng cosine thấp, tài liệu khác có BM25 trung bình và cosine cao.

1. Vì sao cộng hai điểm trực tiếp có thể không hợp lý?
2. Nêu hai cách kết hợp điểm/thứ hạng.
3. Viết công thức RRF.
4. Thiết kế validation để chọn trọng số hoặc tham số fusion mà không dùng test.

### Bài 5 – Chẩn đoán leakage và drift

Một mô hình phân loại ticket đạt F1 rất cao trên test ngẫu nhiên. Sau triển khai, F1 giảm mạnh khi công ty thay mẫu email và thêm sản phẩm mới.

1. Nêu các dạng leakage có thể khiến test ngẫu nhiên quá lạc quan.
2. Đề xuất split theo thời gian hoặc sản phẩm để đánh giá khả năng chuyển giao.
3. Các chỉ số drift nào cần theo dõi cho văn bản và metadata?
4. Khi tokenizer hoặc taxonomy sản phẩm thay đổi, cần phiên bản hóa và đánh giá lại những thành phần nào?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** BoW là baseline đơn giản; word n-gram TF-IDF giữ cụm như “không đăng nhập”; char n-gram có thể chịu lỗi gõ và biến thể ký tự. Không loại “không” vì nó đảo nghĩa. Nên chuẩn hóa Unicode NFC, chữ hoa/thường theo quy tắc và dùng bộ tách từ tiếng Việt đã kiểm tra; có thể so sánh word-only với word+char trên cùng split và metric. Không kết luận từ một lần chia.

**Bài 2.** Tiêu đề/nội dung là text; số ticket 30 ngày là numeric; kênh và loại sản phẩm là categorical. Dùng TfidfVectorizer riêng cho từng trường, SimpleImputer/StandardScaler cho numeric và OneHotEncoder cho categorical trong ColumnTransformer. Resolution note hoặc mã đội xử lý sau khi phân công là trường nguy cơ leakage. So sánh ba baseline trên cùng split, báo cáo F1/recall theo lớp, chi phí và độ trễ.

**Bài 3.** Một truy vấn có nhiều tài liệu liên quan và cần sắp xếp theo mức phù hợp, nên đây là retrieval/ranking. Dùng TF-IDF cosine và BM25 làm baseline. Có thể dùng Recall@k, MRR và nDCG@k. Quyền truy cập phải là bộ lọc cứng trước khi trả kết quả, không phải điểm cộng/trừ.

**Bài 4.** Thang điểm khác nhau nên BM25 có thể lấn át cosine khi cộng trực tiếp. Có thể chuẩn hóa/calibrate điểm trên validation hoặc dùng rank fusion như RRF. Công thức RRF là tổng \(1/(k+\operatorname{rank}_m(d))\) qua các bộ truy hồi. Chia theo query/session hoặc thời gian, chọn trọng số và k trên validation, rồi chỉ đánh giá test sau khi khóa.

**Bài 5.** Template email có thể chứa dấu hiệu nhãn, ticket gần trùng hoặc cùng khách hàng/sản phẩm nằm ở train và test, trường được tạo sau xử lý có thể rò rỉ. Dùng temporal holdout và group holdout theo sản phẩm/nguồn nếu mục tiêu là sản phẩm mới. Theo dõi token ngoài vocabulary, phân phối độ dài, tỷ lệ missing, unknown category, tỷ lệ template, metric theo sản phẩm/ngôn ngữ và thời gian. Khi thay tokenizer/taxonomy, version hóa corpus, preprocessing, vocabulary/IDF hoặc index, encoder metadata, mô hình và bộ đánh giá.

</details>

## 16. Mẫu đặc tả pipeline văn bản và truy hồi

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Phân loại, định tuyến, tìm kiếm hay xếp hạng |
| Đơn vị dữ liệu | Tài liệu, đoạn văn, ticket, query-document pair hoặc phiên tìm kiếm |
| Trường văn bản | Title, body, description, comment và thời điểm khả dụng |
| Chuẩn hóa | Unicode, chữ hoa/thường, HTML, URL, stop words |
| Tokenizer | Ngôn ngữ, thư viện, từ điển, phiên bản và cấu hình |
| Biểu diễn | BoW, word/char n-gram, TF-IDF hoặc BM25 |
| Metadata | Numeric, categorical, filter cứng và feature mềm |
| Mô hình | Naive Bayes, Logistic Regression, Linear SVM, SGD hoặc ranker |
| Kết hợp | Early fusion, late fusion, RRF hoặc reranking |
| Đánh giá | F1/PR-AUC hoặc Recall@k/MRR/MAP/nDCG |
| Split | Theo lớp, query, session, nhóm, sản phẩm hoặc thời gian |
| Leakage | Trùng văn bản, trường tương lai, exposure/click bias và vocabulary |
| Vận hành | Độ trễ, kích thước index, cập nhật corpus, quyền truy cập và fallback |
| Giám sát | Vocabulary drift, unknown metadata, metric khi có nhãn và chất lượng top-k |
| Phiên bản | Corpus, tokenizer, vectorizer/index, metadata schema, model và cấu hình |

**Nguyên tắc cốt lõi:** Đặc trưng văn bản cổ điển cung cấp một baseline mạnh, dễ kiểm tra và có thể kết hợp linh hoạt với metadata. Với phân loại, nối các biểu diễn trong pipeline rồi huấn luyện mô hình phù hợp với dữ liệu thưa. Với truy hồi, xếp hạng tài liệu bằng TF-IDF/cosine hoặc BM25, áp dụng điều kiện quyền truy cập như bộ lọc cứng và kết hợp tín hiệu bằng phương pháp có kiểm chứng. Luôn fit vocabulary và bước tiền xử lý trong phạm vi dữ liệu được phép, đánh giá theo đúng đơn vị query hoặc mẫu, và quản lý phiên bản khi corpus hay tokenizer thay đổi.
