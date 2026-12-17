# Multinomial, Bernoulli và Complement Naive Bayes cho dữ liệu phù hợp

Naive Bayes là họ mô hình phân loại xác suất dựa trên định lý Bayes và giả định độc lập có điều kiện giữa các đặc trưng khi đã biết lớp. Ba biến thể thường gặp xử lý dữ liệu theo những cách khác nhau:

- **Multinomial Naive Bayes (MNB):** phù hợp với đặc trưng đếm không âm, chẳng hạn số lần một từ xuất hiện trong tài liệu.
- **Bernoulli Naive Bayes (BNB):** phù hợp với đặc trưng nhị phân, chẳng hạn một từ có xuất hiện hay không.
- **Complement Naive Bayes (CNB):** dùng thống kê của phần dữ liệu thuộc các lớp còn lại để xây dựng trọng số, thường được cân nhắc cho dữ liệu đếm có mất cân bằng lớp.

Ba mô hình đều có thể dùng cho phân loại văn bản, nhưng biểu diễn dữ liệu và cách tính điểm khác nhau. Chọn đúng biến thể giúp mô hình phản ánh câu hỏi của bài toán; chọn sai có thể làm mất thông tin hoặc đưa vào những giả định không phù hợp.

Bài học thuộc chương **Phân loại xác suất** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào cách chọn Multinomial, Bernoulli hoặc Complement Naive Bayes theo kiểu dữ liệu và cách đánh giá chúng một cách công bằng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn giải định lý Bayes và giả định độc lập có điều kiện của Naive Bayes.
2. Phân biệt đặc trưng đếm, nhị phân và trọng số không âm.
3. Viết công thức xác suất và log-score của Multinomial và Bernoulli Naive Bayes.
4. Giải thích smoothing và vai trò của tham số \(\alpha\).
5. Mô tả ý tưởng của Complement Naive Bayes và lý do nó có thể hữu ích khi lớp mất cân bằng.
6. Chọn biến thể phù hợp với cách biểu diễn dữ liệu và mục tiêu dự báo.
7. Xây dựng Pipeline với CountVectorizer và scikit-learn.
8. So sánh mô hình bằng cross-validation, metric theo lớp và test độc lập.
9. Nhận diện giới hạn của giả định độc lập, xác suất chưa hiệu chuẩn và nguy cơ data leakage.

## 2. Nền tảng xác suất của Naive Bayes

Giả sử cần dự đoán lớp \(C\) từ vector đặc trưng:

\[
x=(x_1,x_2,\ldots,x_d).
\]

Theo định lý Bayes:

\[
P(C=c\mid x)=
\frac{P(x\mid C=c)P(C=c)}{P(x)}.
\]

Trong cùng một bài toán, \(P(x)\) giống nhau với mọi lớp. Vì vậy, lớp dự đoán có thể tìm bằng:

\[
\hat c=
\arg\max_c P(x\mid C=c)P(C=c).
\]

### 2.1. Giả định độc lập có điều kiện

Naive Bayes giả định các đặc trưng độc lập với nhau khi đã biết lớp:

\[
P(x\mid C=c)=
\prod_{j=1}^{d}P(x_j\mid C=c).
\]

Do đó:

\[
\hat c=
\arg\max_c
P(C=c)\prod_{j=1}^{d}P(x_j\mid C=c).
\]

Đây là giả định mạnh. Trong văn bản, các từ thường xuất hiện cùng nhau; trong dữ liệu thực tế, số lần truy cập và thời gian hoạt động có thể tương quan. Dù giả định không hoàn toàn đúng, Naive Bayes vẫn có thể phân loại tốt nhờ cách ước lượng đơn giản và ổn định.

### 2.2. Dùng log để tính toán

Tích của nhiều xác suất nhỏ có thể bị underflow trong máy tính. Ta lấy log:

\[
\log P(C=c\mid x)
\propto
\log P(C=c)+
\sum_{j=1}^{d}\log P(x_j\mid C=c).
\]

Vì log là hàm tăng, lớp có log-score lớn nhất cũng là lớp có xác suất hậu nghiệm lớn nhất. Các thuật toán Naive Bayes thường tính trong miền log để tăng độ ổn định số học.

### 2.3. Prior và likelihood

- **Prior \(P(C=c)\):** xác suất lớp trước khi quan sát đặc trưng. Có thể ước lượng từ tỷ lệ lớp trong train hoặc đặt theo hiểu biết nghiệp vụ.
- **Likelihood \(P(x\mid C=c)\):** mức độ dữ liệu quan sát phù hợp với lớp \(c\).
- **Posterior \(P(C=c\mid x)\):** xác suất lớp sau khi đã quan sát dữ liệu.

Nếu lớp A chiếm 90% train, prior của A thường lớn hơn prior lớp B. Điều này có thể ảnh hưởng dự đoán, đặc biệt khi likelihood của hai lớp không chênh lệch nhiều.

### 2.4. Vì sao cần smoothing?

Nếu một đặc trưng chưa từng xuất hiện trong một lớp, ước lượng xác suất cực đại có thể bằng 0. Trong mô hình tích, chỉ một xác suất bằng 0 có thể khiến likelihood của toàn bộ tài liệu cho lớp đó bằng 0.

**Laplace/Lidstone smoothing** cộng một lượng \(\alpha\) vào số đếm trước khi chuẩn hóa. Nó tránh xác suất bằng 0 và điều tiết mức độ tin vào dữ liệu quan sát:

- \(\alpha=1\): Laplace smoothing.
- \(0<\alpha<1\): Lidstone smoothing nhẹ hơn.
- \(\alpha\) lớn: phân phối được làm phẳng mạnh hơn.

\(\alpha\) là siêu tham số; không có một giá trị luôn tốt cho mọi bộ dữ liệu. Nên chọn bằng validation/CV.

## 3. Multinomial Naive Bayes

Multinomial Naive Bayes mô hình hóa số lần các sự kiện rời rạc xuất hiện trong một mẫu. Trong phân loại văn bản, mỗi đặc trưng thường là số lần một token xuất hiện trong tài liệu.

### 3.1. Biểu diễn dữ liệu

Với từ vựng gồm \(V\) từ:

\[
x=(x_1,x_2,\ldots,x_V),\qquad x_j\in\{0,1,2,\ldots\},
\]

trong đó \(x_j\) là số lần từ \(j\) xuất hiện trong tài liệu. Ví dụ:

| Tài liệu | hoàn | tiền | giao | hàng |
| --- | ---: | ---: | ---: | ---: |
| D1 | 2 | 1 | 0 | 1 |
| D2 | 0 | 0 | 3 | 2 |
| D3 | 1 | 0 | 1 | 1 |

Mỗi hàng là một tài liệu; mỗi cột là một đặc trưng đếm.

### 3.2. Phân phối Multinomial

Với lớp \(c\), giả sử mỗi token được sinh từ một phân phối có tham số:

\[
\theta_{cj}=P(\text{token }j\mid C=c),
\qquad \sum_{j=1}^{V}\theta_{cj}=1.
\]

Likelihood của vector đếm:

\[
P(x\mid C=c)=
\frac{(\sum_jx_j)!}{\prod_jx_j!}
\prod_{j=1}^{V}\theta_{cj}^{x_j}.
\]

Hệ số tổ hợp không phụ thuộc lớp khi so sánh các lớp cho cùng tài liệu, nên có thể bỏ trong phép argmax:

\[
\hat c=
\arg\max_c
\left[
\log P(C=c)+
\sum_{j=1}^{V}x_j\log\theta_{cj}
\right].
\]

### 3.3. Ước lượng xác suất từ số đếm

Gọi \(N_{cj}\) là tổng số lần đặc trưng \(j\) xuất hiện trong tất cả tài liệu thuộc lớp \(c\). Tổng số token của lớp \(c\):

\[
N_c=\sum_{j=1}^{V}N_{cj}.
\]

Với smoothing \(\alpha\):

\[
\boxed{
\hat\theta_{cj}=
\frac{N_{cj}+\alpha}
{N_c+\alpha V}
}.
\]

Mẫu số đảm bảo các xác suất theo từ vựng cộng lại bằng 1.

### 3.4. Ví dụ tính smoothing

Giả sử lớp “Khiếu nại” có tổng số token:

| Token | Số đếm |
| --- | ---: |
| hoàn | 8 |
| tiền | 4 |
| giao | 2 |

Từ vựng có \(V=3\), tổng số token \(N_c=14\). Với \(\alpha=1\):

\[
P(\text{hoàn}\mid\text{Khiếu nại})
=\frac{8+1}{14+3}
=\frac9{17}\approx0{,}529.
\]

Tương tự:

\[
P(\text{tiền}\mid\text{Khiếu nại})=\frac5{17},
\qquad
P(\text{giao}\mid\text{Khiếu nại})=\frac3{17}.
\]

Nếu không smoothing, một từ chưa từng xuất hiện có xác suất 0 và có thể triệt tiêu likelihood của lớp.

### 3.5. Khi nào Multinomial NB phù hợp?

- Dữ liệu là số đếm không âm.
- Tần suất xuất hiện có ý nghĩa: từ xuất hiện 5 lần có thể mang tín hiệu khác với xuất hiện 1 lần.
- Bài toán phân loại văn bản, phân loại sự kiện hoặc dữ liệu dạng histogram.
- Cần mô hình nhanh, ít tham số và dễ làm baseline.

MultinomialNB trong scikit-learn cũng thường được dùng với TF-IDF không âm. Tuy nhiên, TF-IDF là trọng số đã biến đổi chứ không còn là số đếm Multinomial thuần túy; đây là cách dùng thực nghiệm phổ biến, không nên diễn giải xác suất như mô hình sinh số token nguyên bản.

### 3.6. Giới hạn

- Số lần token được xem như các sự kiện độc lập có cùng phân phối trong lớp.
- Thứ tự từ và cấu trúc ngữ pháp không được mô hình hóa.
- Các cụm từ có ý nghĩa kết hợp có thể bị tách thành đặc trưng riêng.
- Token xuất hiện nhiều có thể chi phối score nếu không xử lý biểu diễn phù hợp.
- Chất lượng phụ thuộc tokenization, từ vựng, n-gram và xử lý ngôn ngữ.

## 4. Bernoulli Naive Bayes

Bernoulli Naive Bayes mô hình hóa **sự hiện diện hoặc vắng mặt** của từng đặc trưng. Với văn bản, một từ có xuất hiện trong tài liệu hay không quan trọng hơn việc nó xuất hiện bao nhiêu lần.

### 4.1. Biểu diễn nhị phân

Với \(V\) đặc trưng:

\[
x_j\in\{0,1\},
\]

trong đó \(x_j=1\) nếu token \(j\) xuất hiện và \(x_j=0\) nếu token không xuất hiện.

Ví dụ:

| Tài liệu | hoàn | tiền | giao | hàng |
| --- | ---: | ---: | ---: | ---: |
| D1: “hoàn tiền hoàn tiền” | 1 | 1 | 0 | 0 |
| D2: “giao hàng giao hàng” | 0 | 0 | 1 | 1 |
| D3: “hoàn giao hàng” | 1 | 0 | 1 | 1 |

Trong D1, từ “hoàn” xuất hiện hai lần nhưng đặc trưng Bernoulli vẫn bằng 1.

### 4.2. Phân phối Bernoulli

Với lớp \(c\), đặt:

\[
p_{cj}=P(x_j=1\mid C=c).
\]

Vì mỗi đặc trưng là biến Bernoulli:

\[
P(x_j\mid C=c)=
p_{cj}^{x_j}(1-p_{cj})^{1-x_j}.
\]

Giả định độc lập có điều kiện cho toàn vector:

\[
P(x\mid C=c)=
\prod_{j=1}^{V}
p_{cj}^{x_j}(1-p_{cj})^{1-x_j}.
\]

Log-score:

\[
\boxed{
\log P(C=c)+
\sum_{j=1}^{V}
\left[
x_j\log p_{cj}+
(1-x_j)\log(1-p_{cj})
\right]
}.
\]

Điểm khác biệt quan trọng là **sự vắng mặt cũng đóng góp vào likelihood**. Nếu một từ thường không xuất hiện trong lớp c, việc từ đó vắng mặt có thể là bằng chứng ủng hộ lớp c.

### 4.3. Ước lượng xác suất và smoothing

Gọi \(N_c\) là số tài liệu thuộc lớp \(c\), còn \(N_{cj}\) là số tài liệu lớp \(c\) có đặc trưng \(j\) xuất hiện ít nhất một lần. Với Laplace/Lidstone smoothing:

\[
\boxed{
\hat p_{cj}=
\frac{N_{cj}+\alpha}
{N_c+2\alpha}
}.
\]

Mẫu số có \(2\alpha\) vì biến Bernoulli có hai kết quả: xuất hiện và không xuất hiện.

### 4.4. Ví dụ

Giả sử lớp “Khiếu nại” có 10 tài liệu, trong đó từ “hoàn” xuất hiện ở 8 tài liệu. Với \(\alpha=1\):

\[
P(\text{hoàn có xuất hiện}\mid\text{Khiếu nại})
=\frac{8+1}{10+2}
=0{,}75.
\]

Do đó:

\[
P(\text{hoàn vắng mặt}\mid\text{Khiếu nại})
=1-0{,}75=0{,}25.
\]

Khi một tài liệu mới không chứa từ “hoàn”, Bernoulli NB vẫn đưa xác suất vắng mặt 0,25 vào likelihood của lớp này.

### 4.5. Vai trò của từ vắng mặt

Giả sử từ “lỗi” xuất hiện trong 90% tài liệu khiếu nại và chỉ 5% tài liệu không khiếu nại. Khi một tài liệu không có từ “lỗi”, sự vắng mặt có thể làm giảm score của lớp khiếu nại và tăng tương đối score lớp còn lại.

Điều này hữu ích khi:

- Từ vựng có tín hiệu qua cả sự xuất hiện và không xuất hiện.
- Tài liệu ngắn, trong đó sự hiện diện của một vài từ quan trọng.
- Dữ liệu được biểu diễn tự nhiên dưới dạng binary.

Tuy nhiên, với từ vựng rất lớn, phần lớn từ đều vắng mặt trong mỗi tài liệu. Khi đó, đóng góp từ các số 0 có thể rất lớn; smoothing và lựa chọn từ vựng ảnh hưởng đáng kể.

### 4.6. Khi nào Bernoulli NB phù hợp?

- Đặc trưng thực sự là có/không.
- Số lần lặp lại không mang thêm nhiều thông tin.
- Bài toán phân loại văn bản ngắn hoặc dữ liệu nhị phân.
- Sự vắng mặt của một đặc trưng có ý nghĩa phân biệt.

Nếu số lần xuất hiện là quan trọng, Multinomial NB thường là điểm bắt đầu tự nhiên hơn. Có thể thử cả hai trên cùng validation để kiểm chứng.

## 5. Complement Naive Bayes

Complement Naive Bayes được đề xuất như một biến thể của Multinomial NB, đặc biệt hữu ích trong một số bài toán văn bản có phân bố lớp mất cân bằng. Thay vì ước lượng trọng số cho lớp chỉ từ các tài liệu thuộc lớp đó, CNB sử dụng thống kê từ **phần bù của lớp**: tất cả tài liệu thuộc các lớp còn lại.

### 5.1. Ý tưởng phần bù

Với lớp \(c\), tập phần bù là:

\[
\bar D_c=\{d_i:y_i\ne c\}.
\]

Nếu có ba lớp A, B, C:

- Phần bù của A gồm tài liệu lớp B và C.
- Phần bù của B gồm tài liệu lớp A và C.
- Phần bù của C gồm tài liệu lớp A và B.

CNB học một phân phối đặc trưng từ dữ liệu không thuộc lớp c, sau đó dùng trọng số của phân phối phần bù để nhận diện tài liệu nào ít giống phần bù và phù hợp hơn với lớp c.

### 5.2. Ước lượng phân phối phần bù

Gọi \(N_{\bar c,j}\) là tổng số lần đặc trưng \(j\) xuất hiện trong các tài liệu không thuộc lớp \(c\). Một ước lượng có smoothing:

\[
\hat\theta_{\bar c,j}=
\frac{N_{\bar c,j}+\alpha}
{\sum_{r=1}^{V}N_{\bar c,r}+\alpha V}.
\]

Các giá trị \(\hat\theta_{\bar c,j}\) tạo thành phân phối token trong phần bù của lớp c.

### 5.3. Trọng số Complement

Một dạng trọng số thường dùng:

\[
w_{cj}=-\log\hat\theta_{\bar c,j}.
\]

Trọng số này lớn khi token j ít xuất hiện trong phần bù của lớp c. Khi tài liệu chứa token đó, nó có thể đóng góp bằng chứng ủng hộ lớp c.

Trong cách trình bày chuẩn hóa của Complement NB, các trọng số có thể được chuẩn hóa theo tổng trị tuyệt đối:

\[
\tilde w_{cj}=
\frac{w_{cj}}{\sum_{r=1}^{V}|w_{cr}|}.
\]

Một dạng score cho tài liệu đếm \(x\) là:

\[
S_c(x)=\sum_{j=1}^{V}x_j\tilde w_{cj},
\qquad
\hat c=\arg\max_c S_c(x).
\]

Đây là phần score theo trọng số Complement. Tùy triển khai, prior của lớp có thể được kết hợp thêm. Trong scikit-learn, tham số norm điều khiển bước chuẩn hóa bổ sung của trọng số; API cũng có các lựa chọn prior. Cần đọc đúng quy ước của thư viện đang dùng khi diễn giải score.

### 5.4. Vì sao Complement có thể hữu ích khi mất cân bằng?

Trong Multinomial NB, phân phối token của lớp thiểu số được ước lượng từ ít tài liệu hơn nên có thể nhiễu. Complement NB ước lượng phân phối phần bù từ tất cả lớp còn lại; với lớp thiểu số, phần bù có thể chứa nhiều dữ liệu hơn và cung cấp ước lượng ổn định hơn cho các token không đặc trưng của lớp đó.

CNB thường được cân nhắc khi:

- Dữ liệu văn bản có lớp mất cân bằng.
- Đặc trưng là số đếm hoặc trọng số không âm.
- Multinomial NB có hiệu năng không đồng đều giữa các lớp.
- Cần một baseline đơn giản cho phân loại văn bản nhiều lớp.

Đây không phải bảo đảm CNB luôn tốt hơn MNB. Phải so sánh bằng cross-validation và metric phù hợp với lớp quan tâm.

### 5.5. Complement NB không phải mô hình cân bằng lớp tự động

CNB điều chỉnh cách ước lượng trọng số dựa trên phần bù. Nó không tự động làm cho số lượng mẫu các lớp bằng nhau, không thay thế resampling hoặc class weighting trong mọi bài toán, và không loại bỏ nhu cầu đánh giá theo lớp.

Nếu dữ liệu mất cân bằng nghiêm trọng, vẫn cần xem:

- Recall/precision/F1 từng lớp.
- Macro F1 hoặc balanced accuracy.
- Confusion matrix.
- PR AUC cho lớp hiếm nếu phù hợp.
- Chi phí của false positive và false negative.

### 5.6. Giới hạn

- CNB vẫn dựa trên đặc trưng không âm và thường được dùng với biểu diễn kiểu Multinomial.
- Không mô hình hóa thứ tự từ hoặc quan hệ ngữ pháp.
- Trọng số phần bù có thể bị ảnh hưởng bởi token hiếm và smoothing.
- Score của CNB không nên tự động được diễn giải như posterior probability đã hiệu chuẩn.
- Hiệu quả phụ thuộc tập từ vựng, n-gram, tiền xử lý và phân bố lớp.

## 6. So sánh ba biến thể

Ba biến thể khác nhau chủ yếu ở cách biểu diễn đặc trưng và cách sử dụng thông tin xuất hiện/vắng mặt.

| Tiêu chí | Multinomial NB | Bernoulli NB | Complement NB |
| --- | --- | --- | --- |
| Đầu vào tự nhiên | Số đếm không âm | Nhị phân 0/1 | Số đếm hoặc trọng số không âm |
| Thông tin chính | Số lần sự kiện xuất hiện | Sự kiện có xuất hiện hay không | Mức độ đặc trưng so với phần bù lớp |
| Số lần lặp lại | Có ảnh hưởng | Bị gộp thành có mặt | Có ảnh hưởng |
| Sự vắng mặt | Không có hạng tử Bernoulli riêng cho từng từ vắng mặt | Được mô hình hóa trực tiếp | Thể hiện gián tiếp qua trọng số phần bù |
| Trọng tâm | Phân phối token trong lớp | Phân phối hiện diện của từng feature | Trọng số dựa trên các lớp còn lại |
| Trường hợp thường thử | Bag-of-words/count | Binary bag-of-words | Văn bản mất cân bằng lớp |

### 6.1. Ví dụ cùng một tài liệu, hai cách biểu diễn

Tài liệu: “giao hàng chậm, giao hàng trễ”.

Giả sử từ vựng gồm giao, hàng, chậm, trễ:

| Token | Multinomial count | Bernoulli presence |
| --- | ---: | ---: |
| giao | 2 | 1 |
| hàng | 2 | 1 |
| chậm | 1 | 1 |
| trễ | 1 | 1 |

Multinomial giữ thông tin từ “giao” và “hàng” xuất hiện hai lần. Bernoulli chỉ ghi nhận mỗi từ có mặt. Nếu số lần lặp là dấu hiệu quan trọng, chuyển sang Bernoulli sẽ làm mất thông tin đó.

### 6.2. Mô hình nào dùng thông tin từ từ vắng mặt?

Bernoulli NB có xác suất cho cả \(x_j=1\) và \(x_j=0\) ở từng đặc trưng. MNB chủ yếu mô hình hóa các sự kiện token được đếm trong tài liệu; độ dài tài liệu được phản ánh qua tổng số token và số lần xuất hiện, không qua một hạng tử hiện diện/vắng mặt riêng cho từng từ.

CNB dùng phân phối phần bù để xây dựng trọng số, vì vậy cách diễn giải của nó khác Bernoulli. Không nên gọi CNB là mô hình Bernoulli chỉ vì nó xét phần bù của lớp.

### 6.3. Chọn mô hình theo câu hỏi

| Câu hỏi dữ liệu | Điểm bắt đầu nên thử |
| --- | --- |
| Một token xuất hiện bao nhiêu lần? | Multinomial NB |
| Token có xuất hiện trong tài liệu hay không? | Bernoulli NB |
| Số đếm không âm, lớp mất cân bằng và MNB chưa tốt? | Complement NB |
| Dữ liệu là vector số liên tục âm/dương? | Không dùng trực tiếp ba biến thể này; cân nhắc Gaussian NB hoặc mô hình phù hợp khác. |
| Dữ liệu có nhiều loại biến hỗn hợp? | Xây dựng biểu diễn thích hợp hoặc chọn mô hình xử lý dữ liệu hỗn hợp. |

Đây là hướng khởi đầu, không phải quy tắc cứng. Hãy thử các biến thể hợp lệ trong cùng thiết kế CV và xem metric theo lớp.

## 7. Vai trò của prior, smoothing và từ vựng

### 7.1. Class prior

Prior có thể được ước lượng từ tỷ lệ lớp trong train:

\[
\hat P(C=c)=\frac{N_c}{N},
\]

trong đó \(N_c\) là số mẫu lớp c và \(N\) là tổng số mẫu.

Nếu lớp cân bằng theo thiết kế hoặc chi phí dự đoán yêu cầu prior khác với tỷ lệ quan sát, có thể cân nhắc đặt prior theo kiến thức nghiệp vụ. Mọi quyết định phải dựa trên thông tin hợp lệ và được ghi rõ.

Trong scikit-learn, các lớp Naive Bayes thường có tùy chọn fit_prior và/hoặc class_prior:

- fit_prior=True: học prior từ dữ liệu huấn luyện.
- fit_prior=False: dùng prior đều theo hành vi của estimator.
- class_prior: cung cấp prior tường minh nếu API của biến thể hỗ trợ.

Không nên thay prior chỉ để làm đẹp một metric trên test. Nếu cần điều chỉnh ngưỡng quyết định hoặc chi phí lớp, hãy lựa chọn trên validation.

### 7.2. Smoothing trong Multinomial và Complement

Với MNB, \(\alpha\) được cộng vào số đếm token trước khi chuẩn hóa. Với CNB, smoothing được áp dụng khi ước lượng phân phối token của phần bù. Khi \(\alpha\) tăng, xác suất/trọng số ít phụ thuộc hơn vào số đếm quan sát được.

### 7.3. Smoothing trong Bernoulli

Bernoulli NB có hai kết quả cho mỗi đặc trưng: có mặt và vắng mặt. Do đó mẫu số có \(2\alpha\):

\[
\hat p_{cj}=\frac{N_{cj}+\alpha}{N_c+2\alpha}.
\]

Nếu \(\alpha\) quá lớn, xác suất có mặt bị kéo về gần 0,5; mô hình ít phân biệt hơn giữa các lớp. Nếu quá nhỏ, đặc trưng hiếm có thể tạo xác suất cực đoan.

### 7.4. Vocabulary và n-gram

Tập từ vựng quyết định không gian đặc trưng. Các lựa chọn phổ biến:

- Unigram: từng token.
- Bigram: cặp token liên tiếp.
- N-gram lớn hơn: cụm dài hơn, giàu ngữ cảnh nhưng tăng số chiều và độ thưa.
- min_df: loại token xuất hiện ở quá ít tài liệu.
- max_df: loại token quá phổ biến trong corpus nếu phù hợp.
- Stop words: loại từ ít thông tin theo ngôn ngữ và mục tiêu.

N-gram có thể giữ cụm như “không nhận”, “giao chậm”, “hoàn tiền”. Nhưng tiếng Việt cần lưu ý tách từ: khoảng trắng thường ngăn âm tiết, không nhất thiết ngăn từ. Với dữ liệu tiếng Việt thực tế, cần bước word segmentation phù hợp trước CountVectorizer hoặc dùng tokenizer tùy chỉnh. Không nên coi mỗi âm tiết tách bởi dấu cách luôn là một từ hoàn chỉnh.

### 7.5. Tokenization và chuẩn hóa

Quy trình văn bản có thể gồm:

1. Chuẩn hóa Unicode.
2. Chuẩn hóa chữ hoa/thường nếu phù hợp.
3. Xử lý URL, email, số, emoji theo mục tiêu.
4. Tách từ hoặc tokenization.
5. Tạo n-gram và từ vựng.
6. Vector hóa thành count hoặc binary.

Không loại bỏ phủ định hoặc dấu hiệu cảm xúc một cách máy móc. Ví dụ “không tốt” khác “tốt”; nếu xóa từ “không”, tín hiệu có thể bị đảo.

## 8. Count, binary và TF-IDF

### 8.1. CountVectorizer

CountVectorizer tạo ma trận số lần token xuất hiện. Đây là biểu diễn tự nhiên cho MNB và CNB:

\[
X_{ij}=\text{số lần token }j\text{ xuất hiện trong tài liệu }i.
\]

Đầu vào là số không âm, thường lưu dưới dạng sparse matrix để tiết kiệm bộ nhớ.

### 8.2. Binary count

Nếu đặt binary=True, mỗi phần tử được chuyển thành:

\[
X_{ij}=\begin{cases}
1,&\text{token }j\text{ xuất hiện trong tài liệu }i,\\
0,&\text{ngược lại}.
\end{cases}
\]

Đây là biểu diễn phù hợp để dùng Bernoulli NB. Có thể dùng ma trận nhị phân cho các bộ phân loại khác, nhưng Bernoulli NB có mô hình xác suất hiện diện/vắng mặt riêng.

### 8.3. TF-IDF

TF-IDF giảm trọng số token xuất hiện trong nhiều tài liệu và tăng tương đối vai trò token đặc trưng hơn. Giá trị thường không âm nếu dùng cấu hình thông thường.

MultinomialNB và ComplementNB thường được thử với TF-IDF trong thực tế văn bản, dù cách diễn giải xác suất Multinomial thuần túy không còn hoàn toàn đúng vì TF-IDF không phải số lần sự kiện nguyên. BernoulliNB thường cần biểu diễn nhị phân; nếu đưa TF-IDF trực tiếp, phải xác định rõ ngưỡng chuyển thành có/không hoặc chọn một quy trình khác.

### 8.4. Không trộn lẫn kiểu dữ liệu

| Đầu vào | MNB | BNB | CNB |
| --- | --- | --- | --- |
| Count không âm | Phù hợp | Có thể nhị phân hóa, nhưng không giữ số lần | Phù hợp |
| Binary 0/1 | Có thể dùng như số đếm | Phù hợp tự nhiên | Có thể dùng, nhưng thông tin số lần đã bị bỏ |
| TF-IDF không âm | Thường dùng thực nghiệm | Cần ngưỡng/binarize có chủ đích | Thường dùng thực nghiệm |
| Giá trị âm sau chuẩn hóa | Không phù hợp | Không phù hợp | Không phù hợp |

Không dùng StandardScaler theo cách tạo giá trị âm cho các biến thể Multinomial/Bernoulli/Complement. Các mô hình này yêu cầu đặc trưng không âm; nếu cần chuẩn hóa, chọn biến đổi bảo toàn miền không âm và có ý nghĩa.

## 9. Quy trình chọn biến thể theo bài toán

Một quy trình có thể bắt đầu từ câu hỏi về ý nghĩa của đặc trưng:

1. Nếu số lần xuất hiện có ý nghĩa, bắt đầu với CountVectorizer + MultinomialNB.
2. Nếu chỉ cần biết token có mặt hay không, thử CountVectorizer(binary=True) + BernoulliNB.
3. Nếu dữ liệu đếm không âm và lớp mất cân bằng, đưa ComplementNB vào nhóm ứng viên.
4. Dùng cùng split và cùng metric để so sánh các biến thể hợp lệ.
5. Kiểm tra lỗi theo lớp, nhóm dữ liệu và loại tài liệu.
6. Giữ test độc lập để xác nhận cấu hình đã chọn.

### 9.1. Không chọn chỉ bằng accuracy

Nếu lớp “khẩn cấp” hiếm nhưng bỏ sót rất tốn kém, accuracy cao có thể che recall thấp. Có thể dùng:

- Macro F1: mỗi lớp có trọng số ngang nhau trong trung bình F1.
- Balanced accuracy: trung bình recall theo lớp.
- Precision/recall từng lớp.
- Confusion matrix để nhìn loại nhầm lẫn.
- PR AUC/Average Precision cho lớp dương hiếm khi phù hợp.

Chọn metric theo quyết định thực tế. Ví dụ ưu tiên recall có thể tăng false positive; ưu tiên precision có thể bỏ sót nhiều trường hợp.

### 9.2. Đánh giá theo cùng điều kiện

Khi so MNB, BNB và CNB:

- Dùng cùng tập train/test.
- Dùng cùng các fold CV.
- Không để một mô hình nhận dữ liệu đã làm sạch hoặc token hóa tốt hơn mô hình khác mà không ghi rõ.
- Tuning alpha trong cùng quy trình.
- Đảm bảo đầu vào phù hợp từng mô hình: count cho MNB/CNB và binary cho BNB.

Nếu một mô hình dùng unigram còn mô hình khác dùng bigram, kết quả là so sánh cả biểu diễn lẫn thuật toán. Điều đó có thể hữu ích, nhưng phải diễn giải đúng.

### 9.3. Xem lỗi thay vì chỉ nhìn điểm tổng

Đọc các trường hợp:

- Văn bản ngắn hoặc chỉ có một vài token.
- Văn bản có phủ định.
- Từ hiếm hoặc từ mới chưa có trong vocabulary.
- Tài liệu dài có một từ lặp rất nhiều.
- Lớp thiểu số và các lớp dễ nhầm.

Nếu mô hình nhầm “không hoàn tiền” thành “hoàn tiền”, có thể vấn đề nằm ở tokenization/n-gram hơn là chỉ ở alpha. Nếu lớp hiếm bị bỏ sót, cần xem prior, đặc trưng, dữ liệu và metric theo lớp.

## 10. Python với scikit-learn: so sánh MNB, BNB và CNB

Ví dụ dưới đây giả định đã có:

- text_train: danh sách hoặc Series văn bản của tập train.
- text_test: văn bản của tập test độc lập.
- y_train và y_test: nhãn tương ứng.

Ta dùng CountVectorizer trong từng Pipeline để vocabulary chỉ được học từ phần train của mỗi fold. Ba mô hình dùng cùng các fold phân tầng và cùng metric macro F1.

~~~python
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.naive_bayes import (
    BernoulliNB,
    ComplementNB,
    MultinomialNB,
)
from sklearn.pipeline import Pipeline


cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

model_specs = {
    "MultinomialNB": (
        Pipeline([
            ("vect", CountVectorizer(
                binary=False,
                ngram_range=(1, 2),
                min_df=2,
            )),
            ("clf", MultinomialNB()),
        ]),
        {"clf__alpha": [0.1, 0.5, 1.0, 2.0]},
    ),
    "BernoulliNB": (
        Pipeline([
            ("vect", CountVectorizer(
                binary=True,
                ngram_range=(1, 2),
                min_df=2,
            )),
            ("clf", BernoulliNB(binarize=None)),
        ]),
        {"clf__alpha": [0.1, 0.5, 1.0, 2.0]},
    ),
    "ComplementNB": (
        Pipeline([
            ("vect", CountVectorizer(
                binary=False,
                ngram_range=(1, 2),
                min_df=2,
            )),
            ("clf", ComplementNB(norm=False)),
        ]),
        {"clf__alpha": [0.1, 0.5, 1.0, 2.0]},
    ),
}

searches = {}

for name, (pipeline, param_grid) in model_specs.items():
    search = GridSearchCV(
        estimator=pipeline,
        param_grid=param_grid,
        scoring="f1_macro",
        cv=cv,
        refit=True,
        n_jobs=-1,
    )
    search.fit(text_train, y_train)
    searches[name] = search
    print(
        name,
        "best CV macro-F1:",
        search.best_score_,
        "parameters:",
        search.best_params_,
    )

# Chọn ứng viên theo CV; test vẫn được giữ độc lập.
selected_name = max(
    searches,
    key=lambda name: searches[name].best_score_,
)
final_model = searches[selected_name].best_estimator_

test_prediction = final_model.predict(text_test)

print("Selected model:", selected_name)
print(classification_report(y_test, test_prediction))
print(confusion_matrix(y_test, test_prediction))
~~~

### 10.1. Đọc Pipeline

- CountVectorizer học vocabulary từ dữ liệu được đưa vào fit.
- Mỗi fold có vocabulary riêng, không nhìn văn bản validation trước.
- MultinomialNB nhận count không âm.
- BernoulliNB nhận binary 0/1; binarize=None báo rằng dữ liệu đã được nhị phân hóa.
- ComplementNB nhận count không âm và tính trọng số từ phân phối phần bù.
- GridSearchCV chọn alpha bằng cùng StratifiedKFold.
- Mô hình được chọn dựa trên mean CV macro-F1; test chỉ dùng để đánh giá sau lựa chọn.

Nếu tập dữ liệu quá nhỏ để dùng min_df=2 hoặc có lớp ít hơn số fold, cần điều chỉnh số fold và tham số vectorizer theo cỡ dữ liệu. Mỗi fold train phải có đủ mẫu của từng lớp để mô hình fit được.

### 10.2. Tuning vectorizer cùng mô hình

Có thể đưa các lựa chọn biểu diễn vào param_grid:

~~~python
param_grid = {
    "vect__ngram_range": [(1, 1), (1, 2)],
    "vect__min_df": [1, 2, 3],
    "clf__alpha": [0.1, 0.5, 1.0, 2.0],
}
~~~

Chỉ dùng lưới này với Pipeline có bước vect và clf. Với BNB, cần giữ binary=True; nếu thử TF-IDF cho MNB/CNB, phải dùng một pipeline vectorizer riêng phù hợp và đảm bảo dữ liệu đầu ra không âm.

Tuning thêm nhiều tham số làm tăng số cấu hình và nguy cơ overfit vào CV. Nên bắt đầu với một số lựa chọn có giả thuyết rõ ràng.

### 10.3. Đánh giá xác suất

Nếu cần xác suất:

~~~python
test_probability = final_model.predict_proba(text_test)
print("Class order:", final_model.named_steps["clf"].classes_)
print("First probabilities:", test_probability[:5])
~~~

Thứ tự cột xác suất tương ứng với classes_ của classifier. Không mặc định cột thứ hai luôn là lớp dương nếu chưa kiểm tra thứ tự nhãn.

Naive Bayes có thể phân loại tốt nhưng xác suất bị quá tự tin do giả định độc lập có điều kiện không chính xác. Nếu xác suất được dùng để ra quyết định, cần kiểm tra reliability diagram, Brier score hoặc log loss và cân nhắc calibration bằng dữ liệu validation phù hợp. Không fit calibrator trên test cuối.

### 10.4. Lưu ý tiếng Việt

CountVectorizer mặc định tách token theo quy tắc đơn giản dựa trên ký tự và khoảng trắng; nó không tự thực hiện word segmentation tiếng Việt. Với dữ liệu tiếng Việt:

- Chuẩn hóa Unicode nhất quán.
- Tách từ bằng công cụ phù hợp nếu cần.
- Giữ dấu tiếng Việt trừ khi có lý do rõ để chuẩn hóa khác.
- Kiểm tra n-gram sau tách từ, đặc biệt cụm phủ định.
- Fit vocabulary bên trong pipeline/CV.

Ví dụ trên dùng text đã chuẩn bị sẵn; không bao gồm một thư viện tách từ cụ thể vì lựa chọn phụ thuộc môi trường và quy trình dữ liệu.

### 10.5. Giới hạn của ví dụ

- Chưa chạy với một corpus thực tế; kết quả phụ thuộc ngôn ngữ, kích thước dữ liệu và chất lượng nhãn.
- Ba mô hình được so sánh bằng count/binary theo giả định phù hợp, không phải cùng một ma trận đầu vào.
- Nếu chọn giữa nhiều họ mô hình dựa trên CV, điểm CV tốt nhất có thể lạc quan; test độc lập hoặc nested CV giúp đánh giá quy trình lựa chọn.
- Cần khóa phiên bản scikit-learn và lưu cấu hình vectorizer để tái lập.

## 11. Mất cân bằng lớp và prior

Mất cân bằng lớp có thể ảnh hưởng mạnh đến phân loại xác suất. Nếu một lớp chiếm phần lớn dữ liệu, prior học từ train có thể khiến mô hình nghiêng về lớp đó, đặc biệt khi likelihood của các lớp gần nhau.

### 11.1. Prior theo tỷ lệ lớp

Ví dụ tập train có:

- 900 tài liệu lớp Bình thường.
- 100 tài liệu lớp Khiếu nại.

Prior thực nghiệm:

\[
P(\text{Bình thường})=0{,}9,\qquad
P(\text{Khiếu nại})=0{,}1.
\]

Một tài liệu mới cần bằng chứng likelihood đủ mạnh để vượt lợi thế prior của lớp Bình thường.

### 11.2. Khi nào cần điều chỉnh prior?

Nếu tập train được lấy mẫu cân bằng nhân tạo nhưng môi trường triển khai có tỷ lệ lớp khác, prior từ train có thể không phản ánh phân phối thực tế. Có thể:

- Ước lượng prior từ dữ liệu đại diện cho môi trường triển khai.
- Đặt class_prior theo tỷ lệ đã biết và hợp lệ.
- Điều chỉnh ngưỡng quyết định theo chi phí.
- Đánh giá theo giai đoạn và nhóm để phát hiện thay đổi phân phối.

Không dùng test cuối để ước lượng prior rồi báo kết quả như test độc lập nếu test được dành cho đánh giá. Nếu tỷ lệ lớp thay đổi theo thời gian, cần theo dõi label shift và cập nhật quy trình theo dữ liệu hợp lệ.

### 11.3. Resampling

Oversampling hoặc undersampling có thể thay đổi phân phối lớp trong train:

- Oversampling tăng số mẫu lớp thiểu số.
- Undersampling giảm mẫu lớp đa số.
- Các phương pháp tổng hợp có thể tạo mẫu mới, nhưng cần xem giả định và kiểu dữ liệu.

Resampling chỉ thực hiện trong fold train. Nếu resample toàn bộ dữ liệu trước cross-validation, bản sao hoặc mẫu tổng hợp có thể lọt vào cả train và validation.

### 11.4. Complement NB trong bối cảnh này

CNB có thể cải thiện hiệu năng so với MNB trên một số corpus mất cân bằng nhờ ước lượng dựa trên phần bù. Nhưng không phải cơ chế cân bằng lớp tổng quát. Vẫn phải kiểm tra recall/precision từng lớp, macro F1 và confusion matrix; không kết luận CNB tốt hơn chỉ vì được thiết kế cho tình huống mất cân bằng.

## 12. Giả định, giới hạn và diễn giải

### 12.1. Độc lập có điều kiện thường không đúng hoàn toàn

Trong câu “giao hàng rất chậm”, các từ “giao”, “hàng”, “rất”, “chậm” có quan hệ ngữ nghĩa và cú pháp. Naive Bayes nhân xác suất đặc trưng như thể chúng độc lập khi biết lớp. Điều này có thể đếm lặp bằng chứng và tạo xác suất quá tự tin.

N-gram giúp biểu diễn một số cụm từ, nhưng không loại bỏ giả định độc lập: các unigram và bigram vẫn có thể tương quan.

### 12.2. Không mô hình hóa thứ tự đầy đủ

Bag-of-words bỏ thứ tự từ. Hai câu:

- “khách khen dịch vụ, không phàn nàn”
- “khách phàn nàn, không khen dịch vụ”

có thể chia sẻ nhiều token nhưng ý nghĩa khác nhau. N-gram, negation handling hoặc mô hình ngôn ngữ có thể giữ thêm ngữ cảnh; đổi lại số chiều và chi phí tăng.

### 12.3. Từ hiếm và từ mới

Token hiếm có thể nhận xác suất nhỏ hoặc trọng số lớn tùy lớp và smoothing. Token không nằm trong vocabulary bị bỏ qua bởi vectorizer. Nếu từ mới quan trọng trong môi trường triển khai, cần theo dõi out-of-vocabulary rate và cập nhật vocabulary theo quy trình được kiểm soát.

Không cập nhật vocabulary bằng cách fit trên test; khi retrain, dùng tập dữ liệu huấn luyện mới được phép.

### 12.4. Xác suất có thể quá tự tin

Naive Bayes thường có thể đạt phân loại tốt dù giả định độc lập không hoàn hảo, nhưng xác suất hậu nghiệm có thể không được hiệu chuẩn. Một dự đoán 0,99 không đồng nghĩa 99% trường hợp tương tự sẽ đúng nếu chưa kiểm tra calibration.

Khi xác suất quan trọng:

- Kiểm tra reliability diagram và Brier score/log loss.
- Xem calibration theo lớp và theo nhóm.
- Dùng calibration trong quy trình validation phù hợp.
- Theo dõi drift vì calibration có thể suy giảm theo thời gian.

### 12.5. Không suy luận nhân quả từ token

Nếu từ “hoàn tiền” thường xuất hiện trong lớp Khiếu nại, điều đó không chứng minh cụm từ gây ra khiếu nại. Nó chỉ là tín hiệu dự báo trong dữ liệu đã quan sát. Muốn kết luận nhân quả cần thiết kế và phương pháp phù hợp khác.

## 13. Data leakage trong phân loại văn bản

Văn bản có nhiều bước biến đổi trước khi fit mô hình. Nếu các bước học từ dữ liệu được chạy trước khi chia tập, thông tin validation/test có thể lọt vào quá trình phát triển.

### 13.1. Những dạng leakage thường gặp

- Fit vocabulary hoặc IDF trên toàn bộ corpus trước khi chia train/test.
- Chọn từ theo chi-square hoặc mutual information bằng toàn bộ nhãn rồi mới cross-validation.
- Chọn n-gram hoặc ngưỡng min_df dựa trên kết quả test.
- Oversample/undersample toàn bộ dữ liệu trước khi chia fold.
- Dùng dữ liệu tương lai hoặc nhãn cập nhật sau prediction time để tạo đặc trưng.
- Đưa nhiều bản sao của cùng tài liệu hoặc cùng người dùng vào cả train và test.

### 13.2. Đặt bước học dữ liệu trong Pipeline

CountVectorizer, TfidfVectorizer và classifier nên nằm trong cùng Pipeline. Khi cross-validation gọi fit trên mỗi fold, vocabulary/IDF chỉ được học từ phần train của fold đó.

Các bước lựa chọn đặc trưng, resampling hoặc calibration cũng phải nằm trong đúng vòng train. Với resampling, có thể cần imbalanced-learn Pipeline để bước resample chỉ chạy trong fold train.

### 13.3. Chia theo thực thể hoặc thời gian

Nếu nhiều tài liệu đến từ cùng một khách hàng, người dùng hoặc cuộc hội thoại, random split theo dòng có thể đưa tài liệu gần như trùng vào cả train và test. Nếu mục tiêu là người dùng mới, chia theo group.

Nếu dự báo tài liệu trong tương lai, dùng time split. Nếu một hội thoại có nhiều tin nhắn, cần xác định thời điểm dự đoán và không để tin nhắn sau đó lọt vào train khi đánh giá tin nhắn trước.

### 13.4. Nested CV khi chọn nhiều cấu hình

Nếu chọn giữa MNB, BNB, CNB, n-gram, alpha và min_df trên cùng CV, điểm tốt nhất có thể lạc quan do đã thử nhiều cấu hình. Dùng test độc lập để xác nhận cuối hoặc nested CV để đánh giá toàn bộ quy trình lựa chọn.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng MNB trên đặc trưng âm | Không phù hợp phân phối Multinomial; estimator có thể lỗi hoặc cho mô hình vô nghĩa. | Dùng count/trọng số không âm. |
| Dùng Bernoulli trên count mà không nhị phân hóa | Số lần lặp không còn được diễn giải đúng theo biến Bernoulli. | Dùng binary vector hoặc binarize có chủ đích. |
| Dùng MNB khi chỉ quan tâm có/không | Có thể để số lần lặp chi phối không cần thiết. | Thử BernoulliNB. |
| Bỏ qua từ vắng mặt trong Bernoulli | Hiểu sai likelihood của mô hình. | Nhớ cả \(p_{cj}\) và \(1-p_{cj}\) trong công thức. |
| Không smoothing | Một token chưa thấy có thể tạo xác suất bằng 0. | Chọn alpha bằng validation/CV. |
| Cho rằng CNB luôn tốt hơn khi lớp mất cân bằng | Kết luận không có bằng chứng trên dữ liệu cụ thể. | So sánh với MNB và metric theo lớp. |
| Diễn giải score CNB như posterior probability | Score trọng số không tự động là xác suất đã hiệu chuẩn. | Kiểm tra API, calibration và metric xác suất. |
| Fit vectorizer trước khi chia fold | Vocabulary/IDF có thể dùng thông tin validation/test. | Đặt vectorizer trong Pipeline. |
| Tách từ tiếng Việt bằng whitespace đơn giản | Một từ nhiều âm tiết có thể bị chia sai; n-gram thiếu ý nghĩa. | Dùng word segmentation hoặc tokenizer phù hợp. |
| Xóa từ phủ định | Đảo hoặc làm mất ý nghĩa câu. | Bảo toàn phủ định và kiểm tra n-gram. |
| Chỉ báo accuracy | Che lỗi ở lớp hiếm. | Báo macro F1, balanced accuracy và metric theo lớp. |
| Chọn prior/threshold bằng test | Test bị dùng để tuning. | Chọn trên train/validation; test xác nhận cuối. |
| Random split khi có tài liệu cùng người dùng | Leakage qua thực thể, điểm đánh giá lạc quan. | Group split hoặc time split theo mục tiêu. |
| Dùng TF-IDF nhưng diễn giải như số đếm nguyên | Sai cách hiểu mô hình sinh. | Ghi rõ đây là biến thể thực nghiệm với trọng số không âm. |

## 15. Checklist trước khi triển khai

**Dữ liệu và biểu diễn**

- [ ] Xác định đơn vị tài liệu và nhãn.
- [ ] Chọn count, binary hoặc TF-IDF theo ý nghĩa đặc trưng.
- [ ] Tokenization phù hợp ngôn ngữ, đặc biệt với tiếng Việt.
- [ ] Bảo toàn phủ định, cụm từ và tín hiệu quan trọng.
- [ ] Đầu vào của MNB/CNB/BNB không âm và đúng kiểu.

**Mô hình**

- [ ] Có baseline MultinomialNB nếu dữ liệu là count.
- [ ] Thử BernoulliNB nếu hiện diện/vắng mặt là tín hiệu chính.
- [ ] Thử ComplementNB nếu count không âm và lớp mất cân bằng.
- [ ] Chọn alpha và prior bằng train/validation.
- [ ] Không mặc định CNB tốt hơn MNB hoặc BNB.

**Đánh giá**

- [ ] Vectorizer nằm trong Pipeline/CV.
- [ ] Split phản ánh người dùng, thời gian hoặc nhóm nếu có.
- [ ] Dùng macro F1/balanced accuracy và metric theo lớp khi cần.
- [ ] Test được giữ riêng khỏi tuning.
- [ ] Kiểm tra calibration nếu sử dụng xác suất.
- [ ] Đọc lỗi phân loại, nhất là phủ định, từ hiếm và lớp thiểu số.

**Vận hành**

- [ ] Lưu vocabulary, cấu hình tokenizer, alpha, prior và phiên bản thư viện.
- [ ] Theo dõi token mới/OOV và thay đổi phân phối lớp.
- [ ] Có quy trình retrain và đánh giá lại khi dữ liệu thay đổi.

## 16. Bài tập thực hành

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả từ dữ liệu thực tế.

### Bài A — Phân biệt Multinomial và Bernoulli

Tài liệu có nội dung “giao hàng giao hàng chậm”.

1. Biểu diễn count cho từ vựng \(\{\text{giao},\text{hàng},\text{chậm}\}\).
2. Biểu diễn binary presence cho cùng từ vựng.
3. Thông tin nào bị mất khi chuyển count sang binary?

### Bài B — Multinomial smoothing

Trong lớp A, số đếm của ba token \(u,v,w\) lần lượt là 6, 2, 0. Tổng số token của lớp là 8. Từ vựng có \(V=3\), \(\alpha=1\).

1. Tính \(P(u\mid A)\), \(P(v\mid A)\), \(P(w\mid A)\).
2. Tổng ba xác suất có bằng 1 không?
3. Vì sao token w không còn xác suất bằng 0?

### Bài C — Bernoulli smoothing

Lớp B có 20 tài liệu. Token “hoàn” xuất hiện trong 15 tài liệu. Với \(\alpha=1\):

1. Tính xác suất token có mặt.
2. Tính xác suất token vắng mặt.
3. Nếu một tài liệu mới không chứa token “hoàn”, likelihood Bernoulli dùng giá trị nào?

### Bài D — Chọn biến thể

Chọn biến thể phù hợp làm ứng viên đầu tiên và giải thích:

1. Dự báo chủ đề email từ số lần mỗi từ xuất hiện.
2. Dự báo loại yêu cầu từ tập từ có/không trong tin nhắn rất ngắn.
3. Phân loại văn bản nhiều lớp, số đếm không âm, lớp nhỏ hơn có hiệu năng kém với MNB.
4. Dự báo từ vector đã StandardScaler nên có giá trị âm.

### Bài E — Smoothing

Một token chưa từng xuất hiện trong lớp A. Nếu không smoothing, xác suất token trong lớp A bằng 0.

1. Điều gì xảy ra với likelihood của tài liệu chứa token đó theo MNB?
2. Smoothing thay đổi ước lượng thế nào?
3. Nếu alpha quá lớn, mô hình có thể gặp vấn đề gì?

### Bài F — Complement NB

Một bộ dữ liệu có ba lớp A, B, C. Hãy viết tập phần bù của từng lớp. Giải thích vì sao phần bù của lớp hiếm có thể chứa nhiều tài liệu hơn chính lớp đó và vì sao điều này có thể giúp ước lượng trọng số ổn định hơn.

### Bài G — Chọn metric đánh giá

Một mô hình phân loại có ba lớp, trong đó lớp C chỉ chiếm 3%. Accuracy là 96%, nhưng recall lớp C bằng 0.

1. Vì sao accuracy chưa phản ánh tốt hiệu năng?
2. Nêu ít nhất ba metric/báo cáo nên xem.
3. Vì sao macro F1 có thể hữu ích?

### Bài H — Data leakage

Một nhóm fit CountVectorizer trên toàn bộ corpus, sau đó chia train/test và chạy cross-validation cho MultinomialNB.

1. Có rủi ro leakage không?
2. Viết lại thứ tự pipeline đúng.
3. Nếu dùng TF-IDF, bước nào phải được fit trong từng fold?

### Bài I — Xử lý tiếng Việt

Một hệ thống tách câu “không nhận được hàng” theo khoảng trắng rồi vector hóa trực tiếp. Mô hình thường nhầm với lớp “nhận hàng”.

1. Tín hiệu nào có thể bị mất hoặc biểu diễn chưa tốt?
2. Vì sao word segmentation và n-gram có thể giúp?
3. Nêu một kiểm tra lỗi cần thực hiện trước khi tuning alpha.

### Bài J — Chọn mô hình bằng CV và test

CV macro F1:

| Mô hình | Mean CV macro F1 |
| --- | ---: |
| MultinomialNB | 0,81 |
| BernoulliNB | 0,76 |
| ComplementNB | 0,84 |

1. Ứng viên nào được chọn theo CV trong bảng?
2. Có nên xem test của cả ba mô hình nhiều lần rồi chọn điểm cao nhất không?
3. Thiết kế xác nhận cuối phù hợp là gì?

## 17. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. Count: \((2,2,1)\).
2. Binary: \((1,1,1)\).
3. Mất thông tin số lần lặp; cả ba token đều chỉ được đánh dấu có mặt.

**Bài B.**

Tổng số đếm \(N_A=8\), \(V=3\), \(\alpha=1\), mẫu số \(8+3=11\):

\[
P(u\mid A)=\frac7{11}\approx0{,}636,
\quad
P(v\mid A)=\frac3{11}\approx0{,}273,
\quad
P(w\mid A)=\frac1{11}\approx0{,}091.
\]

Tổng bằng \(11/11=1\). Token w có xác suất dương nhờ smoothing.

**Bài C.**

\[
P(\text{có}\mid B)=\frac{15+1}{20+2}
=\frac{16}{22}\approx0{,}727.
\]

\[
P(\text{vắng}\mid B)=1-\frac{16}{22}
=\frac6{22}\approx0{,}273.
\]

Nếu token vắng mặt, likelihood Bernoulli dùng xác suất vắng mặt \(6/22\).

**Bài D.**

1. MultinomialNB vì số lần từ xuất hiện là tín hiệu.
2. BernoulliNB vì đặc trưng có/không là cách biểu diễn tự nhiên.
3. ComplementNB là ứng viên đáng thử, nhưng phải xác nhận bằng CV và metric theo lớp.
4. Không dùng trực tiếp ba biến thể này vì đầu vào có giá trị âm; cân nhắc GaussianNB hoặc mô hình phù hợp khác, hoặc thiết kế lại phép biến đổi bảo toàn không âm nếu có căn cứ.

**Bài E.**

1. Một xác suất bằng 0 làm tích likelihood của tài liệu cho lớp A bằng 0.
2. Cộng alpha vào số đếm và alpha nhân số đặc trưng vào mẫu số, tạo xác suất dương cho token chưa thấy.
3. Alpha quá lớn làm phân phối quá phẳng, giảm khả năng phân biệt token giữa các lớp.

**Bài F.**

- \(\bar D_A=D_B\cup D_C\).
- \(\bar D_B=D_A\cup D_C\).
- \(\bar D_C=D_A\cup D_B\).

Nếu A là lớp hiếm, phần bù A gồm phần lớn dữ liệu B và C nên có nhiều tài liệu hơn A. Thống kê token của phần bù có thể ít nhiễu hơn, giúp CNB tạo trọng số phân biệt lớp A. Tuy nhiên hiệu quả còn phụ thuộc token, smoothing và cấu trúc dữ liệu.

**Bài G.**

1. Mô hình có thể dự đoán hai lớp phổ biến và bỏ qua C nhưng vẫn đạt accuracy cao.
2. Xem recall/precision/F1 từng lớp, confusion matrix, macro F1, balanced accuracy và PR AUC one-vs-rest cho lớp C nếu phù hợp.
3. Macro F1 tính trung bình F1 giữa các lớp, giúp lớp nhỏ có tiếng nói ngang hơn trong điểm tổng hợp.

**Bài H.**

1. Có. Vocabulary được học từ cả test trước khi chia, nên thông tin phân phối token của test ảnh hưởng biểu diễn.
2. Chia outer train/test trước; đặt CountVectorizer và MultinomialNB trong một Pipeline; chạy CV trên train; fit lại pipeline trên toàn train; đánh giá test một lần.
3. TfidfVectorizer phải được fit trong từng fold để IDF chỉ dùng phần train của fold.

**Bài I.**

1. Từ phủ định “không” có thể bị bỏ qua hoặc cụm “không nhận” không được biểu diễn như một đơn vị có nghĩa; tokenization tiếng Việt có thể chia âm tiết thay vì từ.
2. Word segmentation tạo đơn vị từ phù hợp hơn; n-gram giữ cụm từ liền nhau như “không nhận”, “nhận hàng”.
3. Kiểm tra confusion matrix và đọc các ví dụ false positive/false negative có chứa phủ định; xác minh tokenizer và vocabulary trước khi tuning alpha.

**Bài J.**

1. ComplementNB có mean CV macro F1 cao nhất 0,84 trong bảng.
2. Không. Dùng test nhiều lần để chọn mô hình biến test thành một phần của tuning.
3. Chọn ứng viên theo CV, khóa pipeline, sau đó đánh giá test độc lập một lần; nếu cần ước lượng toàn bộ quy trình chọn giữa nhiều họ mô hình, dùng nested CV.

## 18. Ghi nhớ

- **Naive Bayes** dùng định lý Bayes và giả định độc lập có điều kiện giữa các đặc trưng khi biết lớp; tính toán thường được thực hiện trong miền log.
- **MultinomialNB** phù hợp với số đếm không âm; số lần xuất hiện đóng góp vào likelihood.
- **BernoulliNB** phù hợp với đặc trưng nhị phân; cả sự hiện diện và vắng mặt đều được mô hình hóa.
- **ComplementNB** ước lượng trọng số từ phần bù của từng lớp và có thể hữu ích với dữ liệu văn bản mất cân bằng; không bảo đảm luôn tốt hơn MNB.
- **Smoothing \(\alpha\)** tránh xác suất bằng 0 và điều tiết mức độ làm phẳng phân phối; cần chọn bằng validation/CV.
- Count, binary và TF-IDF là các cách biểu diễn khác nhau; không diễn giải TF-IDF như số lần token nguyên bản.
- Với tiếng Việt, tokenization và word segmentation ảnh hưởng mạnh tới vocabulary và n-gram; cần bảo toàn phủ định và cụm từ quan trọng.
- Dùng Pipeline để vectorizer chỉ học vocabulary/IDF trong fold train; giữ test độc lập và chọn metric phù hợp mất cân bằng lớp.
- Xác suất Naive Bayes có thể quá tự tin; nếu dùng cho quyết định, hãy kiểm tra calibration và theo dõi drift.
- Trong module **AI_MACHINE_LEARNING**, lựa chọn MNB, BNB hay CNB cần xuất phát từ kiểu dữ liệu, ý nghĩa đặc trưng, mục tiêu dự báo và bằng chứng đánh giá ngoài mẫu.
