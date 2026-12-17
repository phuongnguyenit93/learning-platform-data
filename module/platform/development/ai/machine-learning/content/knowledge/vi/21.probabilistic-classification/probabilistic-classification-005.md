# Làm trơn xác suất và xử lý sự kiện chưa quan sát

## 1. Vì sao mô hình xác suất cần làm trơn?

Một hệ thống lọc email muốn phân loại thư thành spam hoặc bình thường. Trong dữ liệu huấn luyện, từ “khuyến mãi” xuất hiện nhiều lần trong thư spam, còn từ “lịch họp” xuất hiện trong thư bình thường. Nhưng có một từ mới xuất hiện trong email cần dự đoán, hoặc một từ đã có trong dữ liệu nhưng chưa từng xuất hiện trong lớp spam. Mô hình sẽ xử lý những trường hợp này như thế nào?

Trong Naive Bayes, xác suất lớp được tính từ xác suất tiên nghiệm và likelihood của các đặc trưng. Nếu một giá trị chưa từng xuất hiện trong một lớp, ước lượng tần suất trực tiếp có thể bằng 0. Khi nhân các likelihood, chỉ một xác suất bằng 0 cũng có thể làm toàn bộ xác suất của lớp bằng 0. Đây là **zero-frequency problem**.

**Smoothing (làm trơn xác suất)** bổ sung một lượng nhỏ vào số đếm để những sự kiện chưa quan sát trong lớp vẫn có xác suất dương. Phương pháp phổ biến là **additive smoothing**, còn gọi là **Lidstone smoothing**; trường hợp cộng 1 được gọi là **Laplace smoothing**.

Tuy nhiên, cần phân biệt hai tình huống:

- Một giá trị đã thuộc tập giá trị/vocabulary được mô hình biết, nhưng số đếm của nó trong một lớp bằng 0.
- Một giá trị hoàn toàn mới, chưa thuộc vocabulary hoặc bảng mã category của mô hình.

Smoothing giải quyết zero count trong một không gian sự kiện đã xác định. Để xử lý giá trị hoàn toàn mới, hệ thống còn cần quy tắc xây dựng vocabulary, ánh xạ unknown value, token UNK hoặc cách xử lý phù hợp với loại mô hình.

Trong module **AI_MACHINE_LEARNING**, người học chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này giúp người học hiểu cách ước lượng xác suất ổn định khi dữ liệu thưa, nhãn hiếm hoặc xuất hiện category/token chưa từng thấy.

Sau bài học, người học có thể:

1. Giải thích zero-frequency problem trong Naive Bayes và hệ quả của likelihood bằng 0.
2. Tính xác suất bằng Laplace và Lidstone/additive smoothing.
3. Phân biệt smoothing likelihood với smoothing class prior.
4. Chọn cách xử lý token/category chưa từng xuất hiện.
5. Phân biệt MultinomialNB, BernoulliNB, CategoricalNB và GaussianNB khi làm trơn.
6. Tuning alpha trong cross-validation mà không rò rỉ vocabulary hoặc thống kê từ validation.
7. Theo dõi tỷ lệ unknown, đánh giá xác suất và nhận biết giới hạn của smoothing.

## 2. Xác suất trong Naive Bayes

### 2.1. Từ Bayes đến phân loại

Với lớp c và vector đặc trưng x, định lý Bayes cho:

**P(c | x) = P(x | c)P(c) / P(x)**.

Trong đó:

- **P(c):** xác suất tiên nghiệm của lớp (class prior).
- **P(x | c):** likelihood của dữ liệu khi biết lớp c.
- **P(c | x):** xác suất hậu nghiệm (posterior).
- **P(x):** xác suất của dữ liệu quan sát.

Khi so sánh các lớp cho cùng một x, P(x) giống nhau. Vì vậy quy tắc phân loại là:

**ŷ = argmax_c P(c)P(x | c)**.

Naive Bayes giả định các đặc trưng độc lập có điều kiện khi biết lớp:

**P(x | c) = Πⱼ P(xⱼ | c)**.

Giả định này cho phép tính likelihood chung bằng tích các xác suất từng đặc trưng. Nhưng nếu một trong các xác suất thành phần bằng 0, toàn bộ tích cũng bằng 0.

### 2.2. Ví dụ zero-frequency

Giả sử một email có ba từ đặc trưng: “hoàn”, “tiền”, “ngay”. Trong lớp spam, mô hình ước lượng:

- P(hoàn | spam) = 0,30
- P(tiền | spam) = 0,20
- P(ngay | spam) = 0

Likelihood theo giả định Naive Bayes:

**P(x | spam) = 0,30 × 0,20 × 0 = 0**.

Dù hai từ đầu có thể là bằng chứng mạnh, chỉ vì từ “ngay” chưa từng xuất hiện trong lớp spam mà likelihood của cả email trở thành 0.

Vấn đề tương tự xuất hiện với category hiếm, mã sản phẩm mới, tổ hợp giá trị ít gặp hoặc đặc trưng nhị phân hiếm.

### 2.3. Vì sao nhân xác suất trong log-space?

Với nhiều đặc trưng, tích của các xác suất nhỏ có thể bị underflow về 0 do giới hạn số thực máy tính. Thay vì nhân trực tiếp, Naive Bayes thường tính:

**log P(c | x) ∝ log P(c) + Σⱼ log P(xⱼ | c)**.

Log-space giúp tính ổn định hơn và biến tích thành tổng. Nhưng log(0) vẫn không xác định; smoothing giúp xác suất thành phần dương trước khi lấy log.

## 3. Additive smoothing, Laplace và Lidstone

### 3.1. Ước lượng tần suất không làm trơn

Giả sử một đặc trưng rời rạc có V giá trị có thể xảy ra. Trong lớp c, giá trị v xuất hiện Nᵥc lần trên tổng N_c lần quan sát. Ước lượng maximum likelihood là:

**P(v | c) = Nᵥc / N_c**.

Nếu Nᵥc = 0, xác suất bằng 0. Đây chính là zero-frequency problem.

### 3.2. Công thức additive smoothing

Cộng một hằng số α không âm vào số đếm của từng sự kiện:

**P(v | c) = (Nᵥc + α) / (N_c + αV)**.

Trong đó:

- Nᵥc là số lần giá trị v xuất hiện trong lớp c.
- N_c là tổng số quan sát/sự kiện thuộc lớp c theo cách đếm đang dùng.
- V là số giá trị có thể xảy ra trong không gian sự kiện.
- α là mức làm trơn.

Khi α > 0, mọi giá trị trong không gian đã khai báo đều có xác suất dương, kể cả giá trị có số đếm bằng 0.

Mẫu số phải tăng thêm αV để tổng xác suất vẫn bằng 1:

**Σᵥ P(v | c) = Σᵥ(Nᵥc + α)/(N_c + αV) = 1**.

### 3.3. Laplace smoothing

Laplace smoothing là trường hợp đặc biệt:

**α = 1**.

Khi đó:

**P(v | c) = (Nᵥc + 1)/(N_c + V)**.

Mỗi sự kiện nhận thêm một đơn vị đếm giả định. Cách này đơn giản, dễ tính và hữu ích khi dữ liệu thưa.

### 3.4. Lidstone smoothing

Lidstone smoothing dùng một α dương tùy chọn:

**α > 0**.

- α = 1: Laplace smoothing.
- 0 < α < 1: làm trơn nhẹ hơn Laplace.
- α > 1: làm trơn mạnh hơn Laplace.

Trong nhiều thư viện học máy, tham số được đặt tên là alpha. Cần xem đúng công thức của estimator, vì alpha có thể áp dụng cho phân phối likelihood theo từng biến thể Naive Bayes.

### 3.5. Ví dụ tính xác suất

Một lớp spam có 10 lần xuất hiện token trong một vocabulary gồm 5 từ. Số đếm của từ “giao hàng” trong lớp spam bằng 0.

Không làm trơn:

**P(giao hàng | spam) = 0/10 = 0**.

Dùng Laplace smoothing, α = 1:

**P(giao hàng | spam) = (0 + 1)/(10 + 1×5) = 1/15 ≈ 0,0667**.

Dùng Lidstone smoothing, α = 0,5:

**P(giao hàng | spam) = (0 + 0,5)/(10 + 0,5×5) = 0,5/12,5 = 0,04**.

| Cách ước lượng | Tử số | Mẫu số | Xác suất |
| --- | ---: | ---: | ---: |
| MLE, không smoothing | 0 | 10 | 0 |
| Laplace, α = 1 | 1 | 15 | 0,0667 |
| Lidstone, α = 0,5 | 0,5 | 12,5 | 0,0400 |

Các số đếm giả định không phải quan sát thực. Chúng là cách phân bổ một phần khối lượng xác suất cho những sự kiện chưa thấy.

### 3.6. Tác động của alpha

Khi α tăng:

- Số đếm 0 nhận xác suất dương lớn hơn.
- Xác suất của các sự kiện phổ biến bị kéo về gần nhau hơn.
- Phân phối trở nên phẳng hơn.
- Mô hình ít phụ thuộc vào những tần suất nhỏ trong mẫu.

Nếu α quá nhỏ, mô hình vẫn có thể nhạy với số đếm hiếm. Nếu α quá lớn, khác biệt thật giữa các giá trị bị làm mờ, mô hình có thể underfit.

Không có alpha tối ưu chung cho mọi dữ liệu. Nên chọn alpha bằng validation hoặc cross-validation, theo metric và mục tiêu xác suất.

## 4. Smoothing cho Multinomial Naive Bayes

### 4.1. Dữ liệu đếm

MultinomialNB thường dùng cho vector số đếm không âm, ví dụ số lần mỗi từ xuất hiện trong tài liệu. Với vocabulary gồm V token, đặt Nᵥc là tổng số lần token v xuất hiện trong các tài liệu lớp c, và N_c là tổng số token của lớp c.

Ước lượng làm trơn:

**P(token v | c) = (Nᵥc + α)/(N_c + αV)**.

Mỗi lớp có phân phối token riêng. Một token không xuất hiện trong lớp vẫn có xác suất dương khi α > 0.

### 4.2. Ví dụ phân loại văn bản

Vocabulary được xây dựng từ tập train:

**V = {khuyến, mãi, giao, hàng, hoàn}**.

Số đếm token trong lớp spam:

| Token | Số đếm |
| --- | ---: |
| khuyến | 4 |
| mãi | 3 |
| giao | 0 |
| hàng | 1 |
| hoàn | 2 |
| Tổng | 10 |

Với α = 1 và V = 5:

- P(khuyến | spam) = (4+1)/(10+5) = 5/15.
- P(giao | spam) = (0+1)/(10+5) = 1/15.
- P(hoàn | spam) = (2+1)/(10+5) = 3/15.

Tổng các xác suất trên cả vocabulary bằng 1.

### 4.3. Count và TF-IDF

MultinomialNB thường được dùng với CountVectorizer. TF-IDF cũng là đặc trưng không âm và thường được sử dụng thực tế, nhưng giá trị của nó là trọng số chứ không phải số đếm nguyên. Khi đó diễn giải mô hình theo tần suất token thuần túy không còn chính xác như ví dụ đếm.

Nếu dùng TF-IDF, vẫn phải học IDF và vocabulary từ phần train của từng fold. Đặt vectorizer trong Pipeline giúp tránh dùng thống kê toàn bộ dữ liệu.

### 4.4. Từ hiếm và vocabulary

Một token có thể:

- Có trong vocabulary nhưng không xuất hiện ở một lớp: smoothing cho xác suất dương.
- Không có trong vocabulary vì không xuất hiện trong tập train: CountVectorizer mặc định bỏ qua token đó khi transform.

Trường hợp thứ hai không được giải quyết chỉ bằng tăng alpha. Muốn mô hình có biểu diễn cho token mới, cần chính sách OOV/UNK hoặc chấp nhận bỏ qua token ngoài vocabulary.

## 5. Smoothing cho Bernoulli Naive Bayes

### 5.1. Đặc trưng có/không

BernoulliNB dùng đặc trưng nhị phân. Ví dụ mỗi từ có giá trị:

- 1: tài liệu có chứa từ.
- 0: tài liệu không chứa từ.

Với một token j trong lớp c, gọi N₁jc là số tài liệu lớp c có token và N₀jc là số tài liệu không có token. Khi dùng additive smoothing:

**P(xⱼ = 1 | c) = (N₁jc + α)/(N_c + 2α)**.

Tương tự:

**P(xⱼ = 0 | c) = (N₀jc + α)/(N_c + 2α)**.

Mẫu số dùng 2α vì mỗi đặc trưng Bernoulli có hai sự kiện: xuất hiện và không xuất hiện.

### 5.2. Ví dụ

Trong 20 email spam:

- 3 email có từ “hoàn tiền”.
- 17 email không có từ đó.

Với α = 1:

**P(có từ | spam) = (3+1)/(20+2) = 4/22 ≈ 0,1818**.

**P(không có từ | spam) = (17+1)/(20+2) = 18/22 ≈ 0,8182**.

Hai xác suất cộng lại bằng 1.

### 5.3. Khác biệt với MultinomialNB

- MultinomialNB mô hình hóa số đếm/tần suất token; tài liệu dài có thể đóng góp nhiều lần xuất hiện.
- BernoulliNB mô hình hóa sự có mặt/không có mặt; mỗi token đóng góp một biến nhị phân cho mỗi tài liệu.
- BernoulliNB tính cả bằng chứng vắng mặt của token.
- Công thức mẫu số khác nhau: Multinomial dùng tổng token + αV; Bernoulli dùng số tài liệu + 2α cho từng biến nhị phân.

Chọn biến thể theo cách biểu diễn dữ liệu, không chỉ dựa vào tên bài toán văn bản.

## 6. Smoothing cho Categorical Naive Bayes

### 6.1. Category rời rạc

CategoricalNB phù hợp với các đặc trưng phân loại rời rạc, ví dụ:

- Thiết bị: mobile, desktop, tablet.
- Kênh: web, app, store.
- Phương thức thanh toán: card, cash, transfer.

Mỗi đặc trưng j có tập giá trị category riêng với số lượng Kⱼ. Với category t của đặc trưng j trong lớp c:

**P(Xⱼ = t | c) = (Nⱼtc + α)/(Nⱼc + αKⱼ)**.

Nⱼtc là số mẫu lớp c có feature j bằng category t; Nⱼc là số mẫu lớp c dùng để ước lượng phân phối của feature j.

### 6.2. Category có số đếm bằng 0

Giả sử trong lớp gian lận không có giao dịch nào dùng thiết bị tablet, nhưng tablet thuộc tập category đã khai báo. Không smoothing sẽ cho:

**P(tablet | gian lận) = 0**.

Với α = 1 và ba category mobile, desktop, tablet, nếu lớp có 30 mẫu:

**P(tablet | gian lận) = (0+1)/(30+3) = 1/33**.

Smoothing tránh loại bỏ hoàn toàn lớp gian lận chỉ vì một category chưa xuất hiện trong mẫu huấn luyện.

### 6.3. Category hoàn toàn mới

Nếu inference xuất hiện category smartwatch nhưng mô hình chỉ biết mobile, desktop, tablet, category mới không tự động được nhận diện nhờ alpha. Cần quy tắc:

1. Ánh xạ giá trị mới vào một category UNK đã dành sẵn.
2. Hoặc gom category hiếm thành OTHER khi xây dựng schema.
3. Hoặc cập nhật vocabulary/category schema và huấn luyện lại theo quy trình có kiểm soát.

Nếu dùng UNK, nên dành trước một mã category không âm cho mỗi feature. Với CategoricalNB trong scikit-learn, số category được phép có thể được dự trù bằng min_categories; ứng dụng cần ánh xạ unknown vào chỉ số hợp lệ đó. Không truyền mã -1 hoặc một chỉ số vượt quá phạm vi category mà mô hình đã fit.

## 7. Smoothing class prior và likelihood là hai việc khác nhau

### 7.1. Class prior

Class prior là xác suất lớp trước khi quan sát feature:

**P(c) = N_c/N**.

Nếu một lớp hiếm có số mẫu nhỏ, ước lượng prior có thể biến động. Có thể làm trơn prior bằng:

**P(c) = (N_c + αₚ)/(N + αₚK)**,

với K là số lớp và αₚ là tham số smoothing prior.

Công thức này là một lựa chọn ước lượng prior. Không nên mặc định alpha dùng cho likelihood cũng tự động làm trơn prior trong mọi thư viện.

### 7.2. Likelihood

Likelihood mô tả phân phối đặc trưng khi biết lớp, ví dụ P(token | spam). Additive smoothing trên số đếm token/category xử lý zero-frequency trong likelihood.

Hai phần có vai trò khác nhau:

- Prior phản ánh tỷ lệ lớp trong dữ liệu hoặc giả định trước.
- Likelihood phản ánh cách các giá trị feature xuất hiện trong từng lớp.

Nếu lớp không có mẫu huấn luyện nào, smoothing likelihood không tự tạo ra mô hình lớp đáng tin. Cần có dữ liệu hoặc một prior được xác định có chủ đích.

### 7.3. Trong scikit-learn

Các estimator Naive Bayes thường ước lượng class prior từ tần suất lớp nếu không cung cấp prior riêng. Tham số alpha ở MultinomialNB, BernoulliNB và CategoricalNB chủ yếu làm trơn likelihood tương ứng. GaussianNB dùng một cơ chế khác cho variance.

Nếu cần prior tùy chỉnh, kiểm tra tham số class_prior hoặc fit_prior của estimator. Nếu cần prior smoothing theo công thức riêng, cần thiết kế và kiểm tra cách cung cấp prior; không suy luận rằng alpha của feature likelihood cũng đã làm trơn class prior.

## 8. Gaussian Naive Bayes và vì sao không dùng Laplace theo cách rời rạc

### 8.1. Đặc trưng liên tục

GaussianNB mô hình hóa mỗi feature liên tục theo phân phối Gaussian trong từng lớp:

**P(xⱼ | c) = [1/√(2πσ²ⱼc)] exp(−(xⱼ−μⱼc)²/(2σ²ⱼc))**.

Tham số μⱼc và σ²ⱼc được ước lượng từ dữ liệu của lớp c. Vì phân phối Gaussian liên tục, xác suất tại một điểm chính xác được hiểu là mật độ xác suất, không phải xác suất của một category rời rạc.

Không dùng công thức Laplace cộng 1 vào số đếm token cho GaussianNB. Thay vào đó, GaussianNB trong scikit-learn có **var_smoothing**, thêm một lượng nhỏ vào variance để ổn định tính toán khi variance rất nhỏ.

### 8.2. Khi nào GaussianNB gặp vấn đề?

- Một lớp có rất ít mẫu để ước lượng mean/variance.
- Feature có phân phối đa đỉnh hoặc lệch mạnh.
- Variance gần 0.
- Các feature tương quan mạnh, vi phạm giả định độc lập có điều kiện.

Smoothing rời rạc không sửa được các giả định phân phối này. Cần xem dữ liệu, biến đổi phù hợp, thêm dữ liệu hoặc thử mô hình khác.

## 9. Xử lý token chưa từng thấy trong phân loại văn bản

### 9.1. Vocabulary được học từ train

Vectorizer như CountVectorizer xây dựng vocabulary từ văn bản được fit. Khi transform văn bản mới, token ngoài vocabulary thường bị bỏ qua. Điều này giúp số chiều đầu vào nhất quán.

Điều cần tránh là fit vectorizer trên toàn bộ văn bản trước cross-validation. Khi đó validation đã ảnh hưởng vocabulary và thống kê từ, gây leakage ở bước biểu diễn dữ liệu.

Đặt CountVectorizer và MultinomialNB trong cùng Pipeline để mỗi fold học vocabulary chỉ từ train của fold.

### 9.2. Token UNK

Một hệ thống có thể dành một token đặc biệt UNK (unknown) cho những từ chưa có trong vocabulary. Quy trình điển hình:

1. Từ tập train, xác định vocabulary.
2. Các từ rất hiếm có thể được gom thành UNK theo ngưỡng đã định.
3. Trong huấn luyện, những token được gom vào UNK góp phần tạo số đếm cho token này.
4. Khi inference, token ngoài vocabulary được ánh xạ thành UNK.
5. Smoothing đảm bảo UNK có likelihood dương ở mỗi lớp, kể cả lớp chưa có lần xuất hiện nào của UNK.

Nếu chỉ thêm UNK vào danh sách nhưng không có chiến lược để nó xuất hiện trong dữ liệu huấn luyện, smoothing vẫn cho nó xác suất dương, nhưng mô hình chưa học được ý nghĩa thống kê thực tế của nhóm token lạ. Gom từ hiếm thành UNK trong train có thể tạo ước lượng hữu ích hơn.

### 9.3. OOV rate

Có thể theo dõi tỷ lệ token ngoài vocabulary:

**OOV rate = số token trong dữ liệu mới không thuộc vocabulary / tổng số token dữ liệu mới**.

Nếu OOV rate tăng đột biến, có thể:

- Chủ đề văn bản thay đổi.
- Người dùng dùng từ mới hoặc cách viết khác.
- Pipeline tiền xử lý giữa train và inference không đồng nhất.
- Nguồn dữ liệu thay đổi.
- Vocabulary đã quá cũ.

Smoothing không làm vocabulary tự cập nhật. OOV monitoring giúp phát hiện thay đổi mà smoothing không giải quyết.

## 10. Ví dụ Python: MultinomialNB và alpha

Ví dụ dùng CountVectorizer và MultinomialNB để phân loại văn bản. Vectorizer nằm trong Pipeline, nên vocabulary được fit riêng trong từng fold.

~~~python
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.model_selection import GridSearchCV, StratifiedKFold

texts = [
    "khuyen mai giam gia",
    "giao hang nhanh",
    "hoan tien don hang",
    "khuyen mai dac biet",
    "lich hop ngay mai",
    "bao cao cong viec",
    "lich lam viec tuan",
    "hop dong va bao cao",
    "giam gia khuyen mai",
    "cap nhat lich hop",
    "don hang hoan tien",
    "cong viec ngay mai",
]

labels = [
    1, 1, 1, 1,
    0, 0, 0, 0,
    1, 0, 1, 0,
]

pipeline = Pipeline(
    steps=[
        ("vectorizer", CountVectorizer()),
        ("classifier", MultinomialNB()),
    ]
)

param_grid = {
    "classifier__alpha": [0.01, 0.1, 0.5, 1.0, 2.0],
}

cv = StratifiedKFold(
    n_splits=3,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="accuracy",
    cv=cv,
    refit=True,
)

search.fit(texts, labels)

print("Best alpha:", search.best_params_["classifier__alpha"])
print("Best CV accuracy:", search.best_score_)

new_texts = [
    "khuyen mai giao hang",
    "lich hop cong viec",
    "tu khoa hoan toan moi",
]

predictions = search.best_estimator_.predict(new_texts)
print("Predictions:", predictions)
~~~

### 10.1. Đọc kết quả

- CountVectorizer học vocabulary từ train của mỗi fold.
- MultinomialNB ước lượng phân phối token theo lớp.
- Alpha được chọn bằng cross-validation.
- Khi inference có token ngoài vocabulary, CountVectorizer mặc định bỏ qua token đó.
- Smoothing giải quyết token đã nằm trong vocabulary nhưng có số đếm bằng 0 ở một lớp.

Ví dụ minh họa không có đủ dữ liệu để kết luận chất lượng mô hình thực tế. Trong dự án thật, cần nhiều dữ liệu hơn, metric phù hợp và kiểm tra OOV.

## 11. Ví dụ Python: CategoricalNB và category UNK dành sẵn

Với CategoricalNB, mỗi feature category cần được mã hóa thành số nguyên không âm. Ví dụ dưới đây dành mã 3 cho category chưa biết của feature thiết bị, và dùng min_categories để mô hình dự trù bốn giá trị có thể có.

~~~python
import numpy as np
from sklearn.naive_bayes import CategoricalNB

# Feature 1: device: 0=mobile, 1=desktop, 2=tablet, 3=UNK
# Feature 2: channel: 0=web, 1=app, 2=store
X_train = np.array([
    [0, 1],
    [0, 1],
    [1, 0],
    [1, 0],
    [2, 2],
    [0, 0],
    [1, 1],
    [2, 2],
])

y_train = np.array([0, 0, 0, 1, 1, 1, 0, 1])

model = CategoricalNB(
    alpha=1.0,
    min_categories=np.array([4, 3]),
)

model.fit(X_train, y_train)

# smartwatch là category mới, được ứng dụng ánh xạ sang mã UNK=3.
X_new = np.array([
    [3, 1],
    [0, 2],
])

print(model.predict(X_new))
print(model.predict_proba(X_new))
~~~

Trong ví dụ, mã UNK được dành sẵn trong schema của feature thiết bị. Nếu không dự trù category này, chỉ tăng alpha không đủ để truyền một mã mới nằm ngoài phạm vi category đã fit. Ở hệ thống thực, cần lưu mapping category và quy tắc unknown cùng model artifact để training và inference nhất quán.

## 12. Tuning alpha và đánh giá không leakage

### 12.1. Vì sao phải tuning alpha?

Alpha điều khiển mức làm trơn:

- Quá nhỏ: phân phối likelihood có thể phụ thuộc mạnh vào các số đếm hiếm.
- Quá lớn: xác suất các giá trị bị kéo gần nhau, mất thông tin phân biệt.
- Giá trị phù hợp phụ thuộc số mẫu, số category/vocabulary, độ thưa và loại feature.

Có thể thử alpha trên thang log, ví dụ 0,001; 0,01; 0,1; 1; 10. Không nên chọn alpha bằng test cuối.

### 12.2. Đặt vectorizer trong Pipeline

Với dữ liệu văn bản, vocabulary, tokenization và IDF (nếu dùng TF-IDF) đều được học từ dữ liệu. Đặt vectorizer trong Pipeline để mỗi fold fit riêng. Sau đó tuning alpha trong GridSearchCV.

Nếu thử nhiều biến thể tiền xử lý, vocabulary size, n-gram và alpha, tất cả lựa chọn này nên nằm trong inner CV khi cần ước lượng quy trình lựa chọn.

### 12.3. Nested CV

Khi thử nhiều cấu hình rồi chọn cấu hình có điểm CV cao nhất, điểm tốt nhất có thể lạc quan do selection bias.

- Inner CV chọn alpha, vectorizer settings hoặc biến thể Naive Bayes.
- Outer CV đánh giá quy trình lựa chọn trên dữ liệu outer-test chưa tham gia tuning.

Với dữ liệu nhóm hoặc thời gian, cả inner và outer splitter phải tôn trọng cấu trúc đó. Pipeline ngăn leakage từ transformer nhưng không tự sửa cách chia fold sai.

### 12.4. Chọn metric

| Metric | Khi hữu ích |
| --- | --- |
| Accuracy | Lớp tương đối cân bằng và chi phí lỗi gần tương đương |
| Precision | False positive tốn kém |
| Recall | False negative tốn kém |
| F1 | Cần cân bằng precision và recall |
| ROC-AUC | So sánh khả năng xếp hạng ở nhiều threshold |
| PR-AUC / Average Precision | Lớp dương hiếm |
| Log loss | Đánh giá chất lượng xác suất hậu nghiệm |
| Brier score | Đánh giá sai số xác suất |

Smoothing thay đổi xác suất likelihood, nên ngoài accuracy, nên xem log loss hoặc Brier score nếu hệ thống sử dụng xác suất để ra quyết định.

## 13. Những điều smoothing không giải quyết

### 13.1. Smoothing không tạo thông tin mới

Smoothing phân bổ xác suất dương cho sự kiện có số đếm bằng 0 trong không gian đã khai báo. Nó không tạo ra bằng chứng mới và không bảo đảm xác suất sau làm trơn là đúng.

Nếu category chưa từng thấy phản ánh một thay đổi lớn của sản phẩm hoặc hành vi, việc gán một xác suất nhỏ không thay thế được dữ liệu cập nhật.

### 13.2. Smoothing không sửa giả định độc lập

Nếu hai feature tương quan mạnh, Naive Bayes vẫn có thể đếm lặp bằng chứng. Smoothing không loại bỏ phụ thuộc giữa các feature.

### 13.3. Smoothing không sửa data leakage

Nếu vocabulary hoặc số đếm được tạo từ toàn bộ dữ liệu trước khi chia folds, alpha dương không làm quy trình trở nên hợp lệ. Mọi bước học từ dữ liệu phải fit trong train của từng fold.

### 13.4. Smoothing không thay thế xử lý class imbalance

Nếu lớp dương rất hiếm, prior và likelihood vẫn có thể phản ánh sự mất cân bằng. Cần chọn metric, class prior và threshold theo mục tiêu nghiệp vụ. Không nên tăng alpha để cố sửa mất cân bằng lớp mà không hiểu cơ chế.

### 13.5. Smoothing không xử lý concept drift

Nếu phân phối từ vựng, category hoặc tỷ lệ lớp thay đổi theo thời gian, smoothing không tự cập nhật mô hình. Cần theo dõi drift, OOV rate, calibration và hiệu năng theo giai đoạn; cập nhật dữ liệu và huấn luyện lại khi phù hợp.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không smoothing khi có zero count | Một feature có thể làm likelihood lớp bằng 0 | Dùng additive smoothing phù hợp |
| Nghĩ alpha giải quyết mọi token mới | Token ngoài vocabulary vẫn có thể bị bỏ qua hoặc không mã hóa được | Dùng vocabulary/UNK policy |
| Dùng cùng công thức mẫu số cho mọi biến thể | Ước lượng sai phân phối | Phân biệt Multinomial, Bernoulli, Categorical và Gaussian |
| Dùng Laplace alpha=1 theo thói quen | Có thể làm phân phối quá phẳng | Tuning alpha bằng validation |
| Nhầm smoothing likelihood với prior | Hiểu sai xác suất lớp | Xem prior và likelihood riêng |
| Fit vectorizer trên toàn bộ dữ liệu trước CV | Vocabulary và IDF rò rỉ thông tin validation | Đặt vectorizer trong Pipeline |
| Dùng mã category âm hoặc ngoài phạm vi | CategoricalNB không xử lý được giá trị | Dành mã UNK không âm và khai báo cardinality |
| Không theo dõi OOV rate | Không phát hiện dữ liệu mới khác train | Theo dõi unknown theo thời gian và nguồn |
| Dùng GaussianNB nhưng cộng 1 vào số đếm | Áp dụng sai mô hình xác suất | Hiểu var_smoothing và giả định Gaussian |
| Tuning alpha trên test | Test bị dùng trong lựa chọn | Inner CV, outer CV hoặc external test độc lập |
| Coi xác suất đã smoothing là đã calibrated | Xác suất có thể vẫn quá tự tin hoặc lệch | Đánh giá log loss, Brier và calibration |
| Dùng smoothing để sửa feature leakage | Nguyên nhân leakage vẫn còn | Kiểm tra thời điểm sẵn có và pipeline |
| Không kiểm tra schema train/inference | Category code có thể đổi nghĩa | Lưu mapping và version schema cùng model |

## 15. Quy trình thực hành

1. **Xác định loại feature:** token count, binary, category hay continuous.
2. **Chọn biến thể Naive Bayes:** MultinomialNB, BernoulliNB, CategoricalNB hoặc GaussianNB.
3. **Xác định không gian sự kiện:** vocabulary hoặc số category hợp lệ của từng feature.
4. **Thiết kế unknown policy:** UNK, OTHER, bỏ qua token ngoài vocabulary hoặc cập nhật schema.
5. **Kiểm tra zero counts:** xác định các sự kiện có thể vắng mặt trong từng lớp.
6. **Chọn smoothing:** Laplace làm baseline; thử alpha khác bằng validation.
7. **Tách prior và likelihood:** quyết định có cần prior tùy chỉnh hay không.
8. **Đóng gói pipeline:** vectorizer, encoder và estimator phải fit trong từng fold.
9. **Chọn splitter:** stratified, group-aware hoặc time-aware theo dữ liệu.
10. **Tuning:** alpha và các tham số biểu diễn dữ liệu trong inner CV.
11. **Đánh giá:** metric phân loại, log loss, Brier score, calibration và OOV rate.
12. **Kiểm tra triển khai:** mapping category, tokenization và schema phải giống nhau giữa train và inference.
13. **Giám sát:** unknown rate, drift, dữ liệu thiếu và hiệu năng theo thời gian.
14. **Cập nhật có kiểm soát:** bổ sung dữ liệu, điều chỉnh vocabulary hoặc huấn luyện lại khi cần.

## 16. Bài tập tự luyện

### Bài 1 — Zero-frequency

Một lớp có 12 token trong vocabulary gồm 6 từ. Từ “hoàn tiền” chưa xuất hiện trong lớp này.

1. Xác suất MLE của từ đó là bao nhiêu?
2. Tính xác suất với Laplace smoothing.
3. Tính xác suất với Lidstone alpha = 0,5.
4. Vì sao mẫu số phải cộng alpha nhân với V?

### Bài 2 — BernoulliNB

Trong 30 email spam, 6 email có từ “khuyến mãi”, 24 email không có từ đó. Dùng alpha = 1.

1. Tính P(có từ | spam).
2. Tính P(không có từ | spam).
3. Kiểm tra tổng hai xác suất.

### Bài 3 — CategoricalNB

Một lớp có 40 mẫu và feature thiết bị có ba category: mobile, desktop, tablet. Không có mẫu nào dùng tablet trong lớp này.

1. Tính P(tablet | lớp) khi alpha = 1.
2. Nếu category mới smartwatch xuất hiện ở inference nhưng chưa được dành mã, alpha có giải quyết được không?
3. Nêu một cách xử lý unknown category.

### Bài 4 — Chọn biến thể

Chọn biến thể phù hợp và giải thích:

1. Số lần mỗi từ xuất hiện trong tài liệu.
2. Mỗi từ chỉ được biểu diễn có/không.
3. Loại thiết bị và phương thức thanh toán là các category rời rạc.
4. Nhiệt độ và thời gian xử lý là biến liên tục.

### Bài 5 — Smoothing prior và likelihood

Một tập train có 90 mẫu lớp 0 và 10 mẫu lớp 1.

1. Tính class prior MLE của hai lớp.
2. Tính prior với alpha prior = 1 theo công thức cộng đều cho hai lớp.
3. Vì sao smoothing likelihood không tự động có nghĩa prior cũng đã được làm trơn?

### Bài 6 — Vocabulary và OOV

Một vectorizer được fit trên tập train có vocabulary gồm 1.000 từ. Khi inference, một email chứa 20 token, trong đó 5 token không thuộc vocabulary.

1. Tính OOV rate theo token.
2. CountVectorizer mặc định thường làm gì với các token này?
3. Nếu muốn giữ thông tin về token lạ, cần thiết kế gì?
4. Vì sao fit vectorizer trên toàn bộ train và validation trước CV là leakage?

### Bài 7 — Tuning alpha

Một nhóm thử alpha = 0,001; 0,01; 0,1; 1; 10 và chọn giá trị có accuracy CV cao nhất.

1. Vì sao không nên dùng test để chọn tiếp alpha?
2. Nếu muốn đánh giá quy trình lựa chọn alpha, thiết kế inner/outer CV thế nào?
3. Ngoài accuracy, nên xem metric nào nếu xác suất được dùng để xếp hạng rủi ro?

---

## 17. Đáp án tự đối chiếu

**Bài 1.**

- MLE: **0/12 = 0**.
- Laplace: **(0+1)/(12+6) = 1/18 ≈ 0,0556**.
- Lidstone alpha = 0,5: **(0+0,5)/(12+0,5×6) = 0,5/15 = 0,0333**.
- Mẫu số cộng alpha cho mỗi một trong V sự kiện để tổng xác suất trên toàn vocabulary vẫn bằng 1.

**Bài 2.**

- P(có từ | spam) = **(6+1)/(30+2) = 7/32 = 0,21875**.
- P(không có từ | spam) = **(24+1)/(30+2) = 25/32 = 0,78125**.
- Tổng = **1**.

**Bài 3.**

- P(tablet | lớp) = **(0+1)/(40+3) = 1/43 ≈ 0,0233**.
- Không. Alpha chỉ làm trơn các category đã thuộc không gian mã hóa. Category mới cần mã hợp lệ.
- Dành một category UNK/OTHER có chỉ số không âm trong schema, ánh xạ giá trị mới vào mã đó và bảo đảm mô hình được cấu hình để nhận category này.

**Bài 4.**

1. **MultinomialNB**, vì feature là số đếm không âm.
2. **BernoulliNB**, vì mỗi feature là biến nhị phân có/không.
3. **CategoricalNB**, vì feature là category rời rạc.
4. **GaussianNB**, nếu giả định phân phối Gaussian theo lớp là xấp xỉ phù hợp.

**Bài 5.**

- Prior MLE: P(0) = **90/100 = 0,9**; P(1) = **10/100 = 0,1**.
- Với alpha prior = 1 và K = 2: P(0) = **(90+1)/(100+2) = 91/102 ≈ 0,8922**; P(1) = **(10+1)/102 = 11/102 ≈ 0,1078**.
- Alpha trong các estimator Naive Bayes thường áp dụng cho likelihood; prior được ước lượng hoặc cấu hình theo cơ chế riêng. Cần đọc đúng API và không suy diễn hai phần tự động dùng cùng smoothing.

**Bài 6.**

- OOV rate = **5/20 = 0,25 = 25%**.
- CountVectorizer mặc định bỏ qua token ngoài vocabulary khi transform.
- Có thể dành token UNK, gom từ hiếm thành UNK khi train, rồi ánh xạ token mới về UNK khi inference; hoặc theo chính sách bỏ qua nhưng cần giám sát OOV.
- Vocabulary và IDF học từ validation sẽ đưa thông tin của validation vào bước tiền xử lý. Fit vectorizer trong Pipeline để mỗi fold chỉ học từ train.

**Bài 7.**

- Chọn alpha bằng test biến test thành dữ liệu lựa chọn, khiến kết quả cuối không còn đánh giá độc lập.
- Inner CV chọn alpha; outer CV đánh giá quy trình chọn alpha trên các outer-test fold chưa tham gia tuning.
- Xem log loss, Brier score và calibration; nếu lớp dương hiếm, xem thêm PR-AUC/Average Precision và metric theo chi phí nghiệp vụ.

## 18. Ghi nhớ

- **Zero-frequency** xảy ra khi một sự kiện có số đếm bằng 0 trong lớp, làm likelihood thành 0.
- **Additive/Lidstone smoothing** cộng alpha vào số đếm; **Laplace smoothing** là trường hợp alpha = 1.
- Mẫu số phải cộng alpha nhân số sự kiện có thể xảy ra để tổng xác suất bằng 1.
- MultinomialNB làm trơn phân phối token count; BernoulliNB làm trơn cả có và không; CategoricalNB làm trơn category theo từng feature.
- GaussianNB dùng mô hình Gaussian và var_smoothing, không dùng Laplace trên số đếm rời rạc.
- **Class prior** và **feature likelihood** là hai phần riêng; alpha của likelihood không mặc nhiên làm trơn prior.
- Token/category chưa từng thuộc vocabulary/schema cần chính sách OOV/UNK; smoothing không tự tạo mã cho giá trị mới.
- Fit vectorizer, encoder và mọi thống kê trong Pipeline của từng fold; tuning alpha trong inner CV.
- Theo dõi OOV rate, calibration và drift; smoothing không thay thế dữ liệu mới hoặc sửa giả định mô hình.

Làm trơn giúp mô hình xác suất tránh kết luận tuyệt đối chỉ vì một sự kiện chưa xuất hiện trong mẫu huấn luyện. Để xử lý dữ liệu mới đáng tin cậy, cần kết hợp **smoothing đúng công thức, không gian sự kiện được định nghĩa rõ, chính sách UNK/OOV và quy trình đánh giá không leakage**.
