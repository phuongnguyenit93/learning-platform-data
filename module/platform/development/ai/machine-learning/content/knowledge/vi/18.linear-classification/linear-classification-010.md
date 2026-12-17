# So sánh logistic regression với cây quyết định và Naive Bayes

## 1. Vì sao cần so sánh nhiều mô hình phân loại?

Một nền tảng thương mại điện tử muốn dự đoán giao dịch nào có nguy cơ bị hủy. Dữ liệu có thể gồm giá trị đơn hàng, số lần khách đã mua, thời gian từ lần mua gần nhất, loại thiết bị, kênh thanh toán và khu vực. Cùng một tập dữ liệu có thể được học bằng nhiều thuật toán, nhưng mỗi thuật toán nhìn dữ liệu theo một cách khác nhau.

Ba mô hình cơ bản thường dùng làm mốc so sánh là:

- **Logistic Regression:** mô hình xác suất có ranh giới quyết định tuyến tính trong không gian đặc trưng đã biến đổi.
- **Decision Tree (cây quyết định):** chia không gian đặc trưng thành các vùng bằng những điều kiện dạng ngưỡng hoặc nhóm.
- **Naive Bayes:** dùng định lý Bayes và giả định các đặc trưng độc lập có điều kiện theo lớp để tính xác suất lớp.

Không có mô hình nào tốt nhất cho mọi bài toán. Logistic Regression thường là baseline mạnh, dễ diễn giải và cho xác suất hữu ích khi quan hệ log-odds gần tuyến tính. Cây quyết định có thể nắm bắt quan hệ phi tuyến và tương tác mà không cần tự tạo nhiều biến tương tác. Naive Bayes có thể huấn luyện rất nhanh và hoạt động tốt với dữ liệu nhiều chiều, đặc biệt là văn bản, nhưng giả định độc lập có điều kiện có thể không phù hợp với nhiều tập dữ liệu.

Trong module **AI_MACHINE_LEARNING**, người học cần huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào cách hiểu giả định, chuẩn bị dữ liệu, đánh giá công bằng và chọn mô hình dựa trên bằng chứng.

Sau bài học, người học có thể:

1. Giải thích cách Logistic Regression, Decision Tree và Naive Bayes tạo dự đoán.
2. So sánh giả định, khả năng biểu diễn, độ phức tạp và khả năng diễn giải của ba mô hình.
3. Chọn cách tiền xử lý phù hợp với từng thuật toán.
4. So sánh mô hình trên cùng dữ liệu, cùng folds và metric phù hợp.
5. Tuning siêu tham số trong cross-validation mà không rò rỉ dữ liệu.
6. Phân tích confusion matrix, precision, recall, F1, ROC-AUC và xác suất dự đoán.
7. Chọn mô hình theo mục tiêu nghiệp vụ, chi phí sai lầm và yêu cầu vận hành.

## 2. Định nghĩa bài toán phân loại trước khi chọn mô hình

### 2.1. Xác định nhãn và thời điểm dự đoán

Trước khi huấn luyện, cần xác định rõ:

- **Đơn vị dự đoán:** một giao dịch, khách hàng, email hay phiên truy cập?
- **Nhãn:** lớp nào được xem là dương tính?
- **Thời điểm dự đoán:** hệ thống phải đưa ra dự đoán khi nào?
- **Thông tin sẵn có:** những cột nào thực sự đã có tại thời điểm đó?
- **Mục tiêu:** ưu tiên giảm false negative, false positive hay cân bằng cả hai?

Ví dụ dự đoán giao dịch bị hủy: nếu mô hình chạy ngay lúc khách đặt hàng, không được dùng trạng thái giao hàng hoặc lý do hủy được cập nhật sau đó làm đặc trưng. Nếu dùng thông tin tương lai, mọi thuật toán đều có thể đạt điểm cao giả tạo.

### 2.2. Phân loại nhị phân và đa lớp

Với phân loại nhị phân, nhãn có hai giá trị, ví dụ:

- 1: giao dịch bị hủy.
- 0: giao dịch hoàn tất.

Với phân loại đa lớp, có từ ba lớp trở lên, ví dụ:

- 0: bình thường.
- 1: cần kiểm tra.
- 2: gian lận.

Logistic Regression có thể mở rộng sang đa lớp bằng One-vs-Rest hoặc multinomial logistic regression. Decision Tree hỗ trợ trực tiếp nhiều lớp. Naive Bayes cũng hỗ trợ nhiều lớp thông qua xác suất hậu nghiệm.

Cần xác định lớp dương khi tính precision, recall và F1. Trong bài toán đa lớp, phải nêu rõ cách tổng hợp metric: macro, micro hay weighted.

## 3. Logistic Regression: mô hình xác suất với ranh giới tuyến tính

### 3.1. Hàm logistic

Dù tên có chữ Regression, Logistic Regression thường được dùng cho phân loại. Với một quan sát có vector đặc trưng x, mô hình tính điểm tuyến tính:

**z = β₀ + β₁x₁ + β₂x₂ + … + βₚxₚ**.

Sau đó đưa điểm này qua hàm sigmoid:

**P(y=1 | x) = σ(z) = 1 / (1 + e⁻ᶻ)**.

Xác suất đầu ra nằm trong khoảng (0,1). Nếu dùng ngưỡng mặc định 0,5:

- P(y=1 | x) ≥ 0,5: dự đoán lớp 1.
- P(y=1 | x) < 0,5: dự đoán lớp 0.

Ngưỡng 0,5 không phải quy tắc bắt buộc. Có thể điều chỉnh theo chi phí false positive và false negative, nhưng ngưỡng phải được chọn trên validation hoặc inner CV, không chọn bằng test cuối.

### 3.2. Log-odds

Logistic Regression giả định log-odds là hàm tuyến tính của đặc trưng:

**log(P(y=1|x) / (1−P(y=1|x))) = β₀ + xᵀβ**.

Nếu tăng xⱼ một đơn vị và giữ các đặc trưng khác cố định, odds được nhân với:

**odds ratio = eᵝʲ**.

Ví dụ βⱼ = 0,4 thì e⁰·⁴ ≈ 1,49. Khi xⱼ tăng một đơn vị, odds dự đoán của lớp 1 tăng khoảng 49%, giữ các biến khác cố định trong mô hình.

Đây là diễn giải liên hệ trong mô hình, không tự chứng minh xⱼ gây ra kết quả. Nếu đặc trưng đã được standardize, “một đơn vị” là một độ lệch chuẩn, không phải một đơn vị đo gốc.

### 3.3. Hàm mất mát và regularization

Logistic Regression thường tối ưu log loss (binary cross-entropy):

**L = −(1/n) Σᵢ [yᵢ log(pᵢ) + (1−yᵢ)log(1−pᵢ)]**.

Có thể thêm regularization L1 hoặc L2 để hạn chế hệ số:

- L2 co nhỏ hệ số và thường ổn định khi có nhiều đặc trưng tương quan.
- L1 có thể đưa một số hệ số về 0, tạo mô hình thưa.
- Tham số C trong scikit-learn là nghịch đảo cường độ regularization: C nhỏ nghĩa là phạt mạnh hơn; C lớn nghĩa là phạt nhẹ hơn.

Regularization không thay thế việc chọn đặc trưng, xử lý dữ liệu lỗi hoặc đánh giá trên dữ liệu chưa thấy.

### 3.4. Ưu điểm và giới hạn

**Ưu điểm:**

- Tạo xác suất lớp và hệ số tương đối dễ diễn giải.
- Huấn luyện nhanh với dữ liệu vừa và lớn nếu số chiều phù hợp.
- Hoạt động tốt khi ranh giới phân loại gần tuyến tính trong không gian đặc trưng.
- Có thể regularize để kiểm soát overfitting.
- Là baseline tốt cho nhiều bài toán phân loại.

**Giới hạn:**

- Ranh giới mặc định tuyến tính theo đặc trưng đầu vào.
- Quan hệ phi tuyến hoặc tương tác cần được biểu diễn bằng feature engineering.
- Hệ số có thể khó ổn định khi đặc trưng tương quan mạnh.
- Cần scale đặc trưng số trong nhiều tình huống.
- Mặc định 0,5 không nhất thiết phù hợp với chi phí nghiệp vụ.

Nếu quan hệ giữa đặc trưng và log-odds có dạng cong, có thể tạo polynomial/spline features hoặc thử mô hình phi tuyến. Việc tạo thêm đặc trưng phải được thực hiện bên trong pipeline khi phép biến đổi học tham số từ dữ liệu.

## 4. Decision Tree: phân loại bằng các câu hỏi liên tiếp

### 4.1. Cách cây quyết định hoạt động

Decision Tree chia dữ liệu thành các nhánh bằng những điều kiện trên đặc trưng. Ví dụ:

~~~text
                  orders_90d <= 2?
                    /        \
                  Có          Không
                 /              \
       days_since_last       value >= 500?
         > 45 ngày?            /       \
          /     \             Có       Không
        Hủy   Bình thường    Kiểm tra  Bình thường
~~~

Mỗi nút đặt một câu hỏi. Mỗi lá chứa dự đoán lớp hoặc phân phối lớp từ các mẫu huấn luyện rơi vào lá đó.

Cây có thể học các ngưỡng và tương tác mà không cần người xây dựng trước mọi tổ hợp. Ví dụ tác động của số đơn có thể khác nhau tùy nhóm khách hàng hoặc số ngày từ lần mua gần nhất.

### 4.2. Chọn phép chia

Các thuật toán cây thường chọn phép chia làm giảm độ hỗn tạp của nhãn. Hai tiêu chí phổ biến:

**Gini impurity:**

**Gini = 1 − Σₖ pₖ²**.

**Entropy:**

**H = −Σₖ pₖ log₂(pₖ)**.

Trong đó pₖ là tỷ lệ lớp k tại nút. Một nút chỉ có một lớp có impurity bằng 0. Một nút có các lớp cân bằng thường có impurity cao hơn.

Cây chọn phép chia làm giảm impurity theo tiêu chí của thuật toán. Quá trình này diễn ra đệ quy cho tới khi gặp điều kiện dừng hoặc cây đã đạt mức phức tạp cho phép.

### 4.3. Kiểm soát độ sâu và overfitting

Một cây sâu có thể chia dữ liệu thành những vùng rất nhỏ và ghi nhớ nhiễu. Những tham số thường dùng để kiểm soát:

- **max_depth:** độ sâu tối đa.
- **min_samples_split:** số mẫu tối thiểu để tiếp tục chia một nút.
- **min_samples_leaf:** số mẫu tối thiểu ở một lá.
- **max_leaf_nodes:** số lá tối đa.
- **ccp_alpha:** cường độ pruning theo cost-complexity.

Cây quá nông có thể underfit. Cây quá sâu có thể đạt điểm train rất cao nhưng biến động mạnh trên dữ liệu mới. Nên chọn độ phức tạp bằng validation/CV.

### 4.4. Xác suất của cây

Một lá có thể chứa 80 mẫu, trong đó 60 mẫu thuộc lớp 1. Tỷ lệ lớp trong lá là 60/80 = 0,75. Cây có thể dùng tỷ lệ này làm xác suất dự đoán lớp 1.

Xác suất của cây thường là các giá trị theo từng lá, nên có thể khá rời rạc và chưa được hiệu chuẩn tốt. Lá có ít mẫu thường cho ước lượng xác suất thiếu ổn định. Tăng min_samples_leaf có thể giúp các ước lượng ổn định hơn; calibration có thể được xem xét nếu xác suất được dùng để ra quyết định.

### 4.5. Ưu điểm và giới hạn

**Ưu điểm:**

- Nắm bắt quan hệ phi tuyến và tương tác.
- Ít yêu cầu scaling.
- Có thể biểu diễn thành các quy tắc dễ đọc khi cây nông.
- Xử lý đặc trưng số theo ngưỡng.
- Có thể làm việc với nhiều kiểu dữ liệu sau khi mã hóa phù hợp.

**Giới hạn:**

- Cây sâu dễ overfit.
- Cây đơn lẻ có variance cao, thay đổi mẫu có thể làm cấu trúc cây đổi đáng kể.
- Ranh giới chia theo từng trục đặc trưng có thể cần nhiều nút để biểu diễn ranh giới chéo hoặc trơn.
- Feature importance theo impurity có thể thiên lệch về biến có nhiều điểm chia hoặc nhiều mức.
- Xác suất ở lá nhỏ có thể không ổn định.

Một cây đơn lẻ dễ diễn giải hơn nhiều mô hình tổ hợp cây, nhưng không có nghĩa mọi cây đều đơn giản. Cần xem cấu trúc và độ sâu thực tế.

## 5. Naive Bayes: phân loại bằng định lý Bayes

### 5.1. Định lý Bayes

Naive Bayes tính xác suất lớp c dựa trên dữ liệu x:

**P(c | x) = P(x | c)P(c) / P(x)**.

Trong đó:

- **P(c):** prior, xác suất tiên nghiệm của lớp.
- **P(x | c):** likelihood, xác suất quan sát đặc trưng x khi lớp là c.
- **P(c | x):** posterior, xác suất lớp sau khi quan sát x.

Khi so sánh các lớp cho cùng x, mẫu số P(x) giống nhau. Vì vậy có thể chọn lớp có:

**argmax_c P(c)P(x | c)**.

### 5.2. Giả định độc lập có điều kiện

Naive Bayes giả định các đặc trưng độc lập với nhau khi đã biết lớp:

**P(x₁, x₂, …, xₚ | c) = Πⱼ P(xⱼ | c)**.

Đây là giả định đơn giản hóa mạnh. Trong thực tế, các đặc trưng có thể tương quan. Ví dụ số lần truy cập và số trang xem thường cùng tăng khi khách hoạt động nhiều.

Nếu các biến tương quan, Naive Bayes có thể đếm lặp bằng chứng và tạo xác suất quá tự tin. Tuy nhiên, dù giả định độc lập không đúng hoàn toàn, mô hình vẫn có thể phân loại tốt trong một số bài toán.

### 5.3. Các biến thể Naive Bayes

Chọn biến thể theo loại dữ liệu:

| Biến thể | Dữ liệu phù hợp | Ví dụ |
| --- | --- | --- |
| GaussianNB | Đặc trưng số liên tục, mô hình hóa mỗi đặc trưng bằng Gaussian theo lớp | Chiều cao, thời gian xử lý, giá trị đo |
| MultinomialNB | Số đếm hoặc đặc trưng không âm | Số lần từ xuất hiện trong văn bản |
| BernoulliNB | Đặc trưng nhị phân | Từ có xuất hiện hay không |
| CategoricalNB | Đặc trưng phân loại rời rạc được mã hóa thành chỉ số category | Màu sắc, loại thiết bị, kênh |
| ComplementNB | Biến thể thường dùng với dữ liệu văn bản mất cân bằng | Phân loại tài liệu |

Không nên đưa dữ liệu bất kỳ vào bất kỳ biến thể nào. Ví dụ MultinomialNB yêu cầu đặc trưng không âm và phù hợp với ý nghĩa số đếm/tần suất; nó không phải lựa chọn mặc định cho biến đã standardize có giá trị âm.

### 5.4. Gaussian Naive Bayes

GaussianNB giả định mỗi đặc trưng liên tục có phân phối Gaussian riêng trong từng lớp:

**P(xⱼ | c) = [1 / √(2πσ²ⱼc)] exp(−(xⱼ−μⱼc)²/(2σ²ⱼc))**.

Mô hình ước lượng mean μⱼc và variance σ²ⱼc của mỗi đặc trưng trong từng lớp, sau đó kết hợp likelihood theo giả định độc lập có điều kiện.

GaussianNB đơn giản, nhanh và phù hợp làm baseline cho dữ liệu số. Nhưng nếu phân phối mỗi đặc trưng trong từng lớp lệch mạnh, đa đỉnh hoặc có tương quan lớn, giả định Gaussian/độc lập có thể yếu.

### 5.5. Smoothing và xác suất lớp

Với biến thể rời rạc như MultinomialNB hoặc CategoricalNB, một giá trị chưa từng xuất hiện trong một lớp có thể làm likelihood bằng 0. Smoothing cộng một lượng nhỏ vào tần suất giúp tránh xác suất bằng 0.

Trong scikit-learn, tham số **alpha** điều khiển mức smoothing ở các biến thể tương ứng. Alpha quá nhỏ có thể khiến xác suất nhạy với dữ liệu ít; alpha quá lớn có thể làm phân phối quá phẳng.

GaussianNB có tham số **var_smoothing** để thêm một lượng nhỏ vào variance nhằm ổn định tính toán, không phải cùng ý nghĩa với alpha của MultinomialNB.

### 5.6. Ưu điểm và giới hạn

**Ưu điểm:**

- Huấn luyện và dự đoán nhanh.
- Hoạt động tốt với dữ liệu nhiều chiều, đặc biệt là văn bản.
- Cần ít tham số hơn nhiều mô hình khác.
- Có thể làm baseline mạnh khi dữ liệu phù hợp với likelihood giả định.
- Tự nhiên tạo xác suất hậu nghiệm để xếp hạng lớp.

**Giới hạn:**

- Giả định độc lập có điều kiện thường không đúng hoàn toàn.
- GaussianNB có giả định phân phối Gaussian theo từng đặc trưng và lớp.
- Xác suất có thể quá tự tin khi đặc trưng tương quan.
- Cách mã hóa dữ liệu phải phù hợp với biến thể.
- Một số quan hệ tương tác giữa đặc trưng không được mô hình hóa trực tiếp.

## 6. So sánh ba mô hình theo cùng tiêu chí

| Tiêu chí | Logistic Regression | Decision Tree | Naive Bayes |
| --- | --- | --- | --- |
| Cách học | Ước lượng log-odds tuyến tính | Chia không gian thành các vùng | Ước lượng prior và likelihood |
| Ranh giới | Tuyến tính trong không gian feature | Ghép các vùng theo ngưỡng | Theo tỷ số posterior |
| Phi tuyến | Cần tạo feature/biến đổi | Có thể học tự nhiên qua nhiều phép chia | Phụ thuộc biến thể và likelihood |
| Tương tác | Cần tạo biến tương tác hoặc basis | Có thể học qua nhánh | Giả định độc lập làm hạn chế tương tác |
| Scaling | Thường cần cho biến số | Thường không cần | Tùy biến thể và dữ liệu |
| Đặc trưng tương quan | Có thể gây hệ số không ổn định; regularization giúp | Có thể chọn một trong các biến thay thế | Có thể đếm lặp bằng chứng |
| Diễn giải | Hệ số và odds ratio | Quy tắc theo nhánh nếu cây nông | Prior/likelihood, thường khó giải thích từng dự đoán |
| Tốc độ | Thường nhanh | Nhanh sau khi fit | Rất nhanh trong nhiều bài toán |
| Xác suất | Có thể hiệu chuẩn tốt nếu đặc tả phù hợp | Theo tỷ lệ lớp ở lá | Posterior theo giả định likelihood |
| Nguy cơ chính | Underfit nếu ranh giới phi tuyến; nhạy với scale | Overfit và variance cao | Giả định độc lập/phân phối không phù hợp |

### 6.1. Chọn mô hình theo đặc điểm dữ liệu

**Thử Logistic Regression khi:**

- Cần baseline rõ và dễ diễn giải.
- Mối liên hệ giữa đặc trưng và log-odds gần tuyến tính.
- Có nhiều đặc trưng one-hot hoặc sparse.
- Cần xác suất để xếp hạng hoặc ra quyết định theo ngưỡng.
- Muốn kiểm soát hệ số bằng regularization.

**Thử Decision Tree khi:**

- Có quan hệ phi tuyến hoặc tương tác theo ngưỡng.
- Muốn tạo quy tắc ra quyết định dễ trao đổi.
- Dữ liệu có các phân đoạn rõ.
- Muốn giảm phụ thuộc vào scaling.
- Có thể kiểm soát độ sâu và kích thước lá bằng validation.

**Thử Naive Bayes khi:**

- Cần baseline rất nhanh.
- Dữ liệu văn bản dạng bag-of-words hoặc số đếm.
- Số chiều cao và đặc trưng tương đối phù hợp với likelihood.
- Cần một mô hình đơn giản để so sánh.
- Chấp nhận giả định độc lập có điều kiện như một xấp xỉ.

### 6.2. Một mô hình thắng trên metric chưa chắc là lựa chọn tốt nhất

Giả sử Logistic Regression đạt AUC 0,84, cây đạt 0,85 và Naive Bayes đạt 0,82. Nếu cây sâu, khó giải thích, xác suất chưa hiệu chuẩn và biến động mạnh giữa các folds, mức tăng 0,01 có thể không đủ bù chi phí vận hành.

Ngược lại, nếu cần phân loại văn bản với hàng chục nghìn đặc trưng sparse, MultinomialNB có thể là baseline nhanh và cạnh tranh. Cần chọn theo mục tiêu, không chỉ theo danh tiếng thuật toán.

## 7. Tiền xử lý dữ liệu cho từng mô hình

### 7.1. Giá trị thiếu

Cả ba mô hình scikit-learn phổ biến trong bài đều cần xem xét missing values trước khi fit:

- Dùng SimpleImputer cho numeric/categorical.
- Tạo cờ missing nếu trạng thái thiếu có ý nghĩa.
- Fit imputer chỉ trên train của từng fold.
- Không điền thiếu bằng thống kê của toàn bộ dữ liệu trước CV.

Với dữ liệu thời gian, imputation phải tôn trọng cutoff. Không dùng giá trị được cập nhật sau thời điểm dự đoán để điền ngược cho quá khứ.

### 7.2. Scaling

| Mô hình | Scaling numeric | Giải thích |
| --- | --- | --- |
| Logistic Regression | Thường nên dùng | Giúp tối ưu và regularization công bằng hơn giữa các đơn vị |
| Decision Tree | Thường không cần | Chia theo ngưỡng; phép biến đổi đơn điệu thường giữ thứ tự |
| GaussianNB | Không bắt buộc trong trường hợp thông thường | Mean/variance được ước lượng theo lớp; affine scaling dương không đổi nhiều quyết định lý tưởng, nhưng cần chú ý số học và dữ liệu |
| MultinomialNB | Không dùng StandardScaler mặc định | Đầu vào phải không âm và có ý nghĩa count/frequency |
| BernoulliNB | Dùng feature nhị phân | Biểu diễn có/không hoặc nhị phân hóa theo ngưỡng |
| CategoricalNB | Mã category rời rạc | Không xem mã category như đại lượng liên tục |

Scaling không tự làm dữ liệu Gaussian, không xử lý outlier và không thay thế feature engineering.

### 7.3. Mã hóa biến phân loại

Logistic Regression và Decision Tree thường dùng OneHotEncoder cho category không có thứ tự. Không nên đưa mã như city_id = 1, 2, 3 vào mô hình tuyến tính như một đại lượng liên tục nếu khoảng cách giữa mã không có ý nghĩa.

Naive Bayes có CategoricalNB cho đặc trưng category rời rạc. Mỗi cột cần được mã hóa thành các số nguyên category không âm, nhưng số nguyên đó chỉ là mã nhãn; không có ý nghĩa thứ tự.

Với dữ liệu văn bản:

- CountVectorizer hoặc Count features phù hợp với MultinomialNB.
- Binary occurrence phù hợp với BernoulliNB.
- TF-IDF thường được dùng với MultinomialNB trong thực tế, nhưng cần hiểu đây là trọng số không âm chứ không phải số đếm thuần túy.

### 7.4. Feature engineering cho Logistic Regression

Nếu ranh giới thật phi tuyến, có thể thêm:

- PolynomialFeatures.
- Biến tương tác.
- Log transform.
- Spline basis.
- Cyclic sin/cos cho thời gian.

Sau khi thêm biến, regularization và cross-validation giúp kiểm soát độ phức tạp. Các bước học tham số từ dữ liệu phải nằm trong Pipeline.

### 7.5. Đặc trưng cho Decision Tree

Cây có thể học ngưỡng trực tiếp trên numeric features, nên không cần chuẩn hóa chỉ để đưa các cột về cùng scale. Tuy vậy, chất lượng feature vẫn quan trọng:

- Timestamp nên được chuyển thành đặc trưng lịch hoặc thời lượng có ý nghĩa.
- Category nên mã hóa phù hợp.
- ID duy nhất thường không phải feature dự đoán đáng tin.
- Các biến có cardinality cao có thể làm cây tạo nhánh quá đặc thù.

Không scale không có nghĩa là bỏ qua kiểm tra dữ liệu.

## 8. Đánh giá công bằng trên cùng dữ liệu

### 8.1. Nguyên tắc so sánh

Để so sánh ba mô hình:

1. Dùng cùng định nghĩa target và cùng tập quan sát.
2. Chia folds giống nhau.
3. Chọn metric trước khi xem kết quả.
4. Đặt preprocessing trong Pipeline riêng của từng mô hình.
5. Dùng cùng ngân sách tuning hoặc công bố rõ cấu hình cố định.
6. Không chọn mô hình bằng test cuối.
7. Phân tích cả chất lượng dự đoán, xác suất và chi phí vận hành.

Mỗi mô hình có thể cần preprocessing khác nhau. Điều đó không làm phép so sánh mất công bằng, miễn là mỗi pipeline chỉ học từ phần train và dùng thông tin sẵn có như nhau.

### 8.2. Chọn metric theo mục tiêu

| Metric | Ý nghĩa | Khi nào hữu ích |
| --- | --- | --- |
| Accuracy | Tỷ lệ dự đoán đúng | Lớp tương đối cân bằng và chi phí sai lầm tương tự |
| Precision | Trong các dự đoán dương, bao nhiêu là đúng | False positive tốn kém |
| Recall | Trong các mẫu dương thật, mô hình tìm được bao nhiêu | False negative tốn kém |
| F1 | Trung bình điều hòa precision và recall | Cần cân bằng hai chỉ số |
| ROC-AUC | Khả năng xếp hạng dương cao hơn âm | So sánh ranking ở nhiều threshold |
| PR-AUC / Average Precision | Chất lượng precision-recall | Lớp dương hiếm |
| Log loss | Chất lượng xác suất dự đoán | Xác suất được dùng để ra quyết định |
| Brier score | Sai số bình phương của xác suất | Đánh giá xác suất và calibration |

Accuracy có thể gây hiểu nhầm khi dữ liệu mất cân bằng. Ví dụ 98% giao dịch bình thường; mô hình luôn dự đoán bình thường đã đạt 98% accuracy nhưng recall của lớp hủy bằng 0.

### 8.3. Confusion matrix

Với lớp dương là giao dịch bị hủy:

| | Dự đoán hủy | Dự đoán bình thường |
| --- | ---: | ---: |
| Thực tế hủy | True Positive (TP) | False Negative (FN) |
| Thực tế bình thường | False Positive (FP) | True Negative (TN) |

- Precision = TP / (TP + FP).
- Recall = TP / (TP + FN).
- Specificity = TN / (TN + FP).
- F1 = 2 × Precision × Recall / (Precision + Recall).

Cần xem loại sai lầm nào tốn kém hơn. Nếu bỏ sót giao dịch gian lận rất đắt, recall có thể quan trọng. Nếu khóa nhầm giao dịch hợp lệ gây mất khách, precision cũng rất quan trọng.

## 9. Python: so sánh ba mô hình trên cùng folds

Ví dụ sau dùng dữ liệu số giả lập để so sánh Logistic Regression, Decision Tree và Gaussian Naive Bayes. Dữ liệu, folds và metric giống nhau; mỗi mô hình có preprocessing riêng bên trong Pipeline.

~~~python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

# Dữ liệu giả lập có một số đặc trưng hữu ích và đặc trưng nhiễu.
X, y = make_classification(
    n_samples=1500,
    n_features=12,
    n_informative=6,
    n_redundant=2,
    n_repeated=0,
    n_classes=2,
    weights=[0.75, 0.25],
    class_sep=1.0,
    random_state=42,
)

# Tạo một số giá trị thiếu để minh họa imputation trong Pipeline.
rng = np.random.default_rng(42)
missing_mask = rng.random(X.shape) < 0.02
X[missing_mask] = np.nan

models = {
    "logistic_regression": Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            (
                "classifier",
                LogisticRegression(
                    C=1.0,
                    max_iter=2000,
                ),
            ),
        ]
    ),
    "decision_tree": Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                DecisionTreeClassifier(
                    max_depth=5,
                    min_samples_leaf=10,
                    random_state=42,
                ),
            ),
        ]
    ),
    "gaussian_nb": Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("classifier", GaussianNB()),
        ]
    ),
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

scoring = {
    "accuracy": "accuracy",
    "precision": "precision",
    "recall": "recall",
    "f1": "f1",
    "roc_auc": "roc_auc",
    "neg_log_loss": "neg_log_loss",
}

results = {}

for model_name, estimator in models.items():
    scores = cross_validate(
        estimator=estimator,
        X=X,
        y=y,
        cv=cv,
        scoring=scoring,
        return_train_score=False,
        n_jobs=-1,
    )

    results[model_name] = {
        metric: (
            scores[f"test_{metric}"].mean(),
            scores[f"test_{metric}"].std(),
        )
        for metric in scoring
    }

    print(f"\\n{model_name}")
    for metric, (mean_score, std_score) in results[model_name].items():
        if metric == "neg_log_loss":
            mean_score = -mean_score
            label = "log_loss"
        else:
            label = metric

        print(f"{label}: mean={mean_score:.4f}, std={std_score:.4f}")
~~~

### 9.1. Diễn giải ví dụ

- Logistic Regression dùng StandardScaler vì hệ số và regularization nhạy với scale.
- Decision Tree không cần scaler; max_depth và min_samples_leaf hạn chế độ phức tạp.
- GaussianNB ước lượng phân phối Gaussian theo lớp cho từng đặc trưng.
- Cả ba dùng cùng StratifiedKFold và cùng metric.
- Imputer nằm trong Pipeline nên median được fit riêng trên train của từng fold.
- Kết quả trên dữ liệu giả lập chỉ minh họa quy trình; không thể suy ra mô hình nào tốt nhất cho dữ liệu thực.

Scoring của scikit-learn tối đa hóa mọi scorer. Vì vậy **neg_log_loss** là số âm; khi báo cáo log loss, cần đổi dấu về số dương như trong ví dụ.

## 10. Tuning siêu tham số một cách công bằng

### 10.1. Mỗi mô hình có tham số khác nhau

| Mô hình | Tham số cần thử | Tác động |
| --- | --- | --- |
| Logistic Regression | C | C nhỏ phạt mạnh hơn, C lớn phạt nhẹ hơn |
| Logistic Regression | penalty / solver | Chọn dạng regularization và thuật toán tối ưu tương thích |
| Decision Tree | max_depth | Giới hạn độ sâu |
| Decision Tree | min_samples_leaf | Tăng số mẫu tối thiểu mỗi lá để giảm overfit |
| Decision Tree | criterion | Gini hoặc entropy/log loss tùy hỗ trợ |
| Naive Bayes Gaussian | var_smoothing | Ổn định variance nhỏ |
| Naive Bayes Multinomial | alpha | Mức smoothing cho tần suất |
| Naive Bayes Bernoulli | alpha, binarize | Smoothing và cách nhị phân hóa |

Không nên dùng cùng một grid tham số cho các mô hình khác nhau. Cần dùng search space hợp lý cho từng thuật toán, nhưng giữ cùng folds, metric và ngân sách tìm kiếm ở mức có thể so sánh.

### 10.2. GridSearchCV cho từng Pipeline

Ví dụ dùng cùng tập train và inner folds để tuning ba pipeline. Dữ liệu được chia trước thành train và test; test chỉ được dùng sau khi đã chọn cấu hình.

~~~python
from sklearn.model_selection import train_test_split, GridSearchCV

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

inner_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=7,
)

search_spaces = {
    "logistic_regression": {
        "estimator": models["logistic_regression"],
        "params": {
            "classifier__C": [0.01, 0.1, 1.0, 10.0, 100.0],
        },
    },
    "decision_tree": {
        "estimator": models["decision_tree"],
        "params": {
            "classifier__max_depth": [2, 3, 5, 8, None],
            "classifier__min_samples_leaf": [2, 5, 10, 20],
            "classifier__criterion": ["gini", "entropy"],
        },
    },
    "gaussian_nb": {
        "estimator": models["gaussian_nb"],
        "params": {
            "classifier__var_smoothing": np.logspace(-12, -7, 6),
        },
    },
}

searches = {}

for model_name, specification in search_spaces.items():
    search = GridSearchCV(
        estimator=specification["estimator"],
        param_grid=specification["params"],
        scoring="roc_auc",
        cv=inner_cv,
        refit=True,
        n_jobs=-1,
    )

    search.fit(X_train, y_train)
    searches[model_name] = search

    print(
        model_name,
        "best params =", search.best_params_,
        "inner CV AUC =", round(search.best_score_, 4),
    )
~~~

Sau khi chọn cấu hình, có thể đánh giá từng best_estimator_ trên cùng external test:

~~~python
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    roc_auc_score,
    log_loss,
)

for model_name, search in searches.items():
    best_model = search.best_estimator_

    predictions = best_model.predict(X_test)
    probabilities = best_model.predict_proba(X_test)[:, 1]

    print(f"\\n{model_name}")
    print(confusion_matrix(y_test, predictions))
    print(classification_report(y_test, predictions, zero_division=0))
    print("Test ROC-AUC:", round(roc_auc_score(y_test, probabilities), 4))
    print("Test log loss:", round(log_loss(y_test, probabilities), 4))
~~~

**Lưu ý:** Hai đoạn mã dùng một lần chia train/test. Nếu đã dùng test để so sánh ba mô hình rồi tiếp tục thay grid, thay feature hoặc chọn winner dựa trên kết quả test, test đã tham gia lựa chọn. Khi cần ước lượng hiệu năng của cả quy trình chọn mô hình, dùng nested CV hoặc giữ một external test mới chưa từng được xem.

### 10.3. Nested CV để đánh giá quy trình lựa chọn

Nếu muốn báo cáo khả năng tổng quát hóa của quy trình tuning, có thể lồng GridSearchCV vào cross_validate:

~~~python
from sklearn.model_selection import cross_validate

outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

for model_name, specification in search_spaces.items():
    inner_search = GridSearchCV(
        estimator=specification["estimator"],
        param_grid=specification["params"],
        scoring="roc_auc",
        cv=inner_cv,
        refit=True,
        n_jobs=-1,
    )

    nested_result = cross_validate(
        estimator=inner_search,
        X=X,
        y=y,
        scoring="roc_auc",
        cv=outer_cv,
        return_estimator=True,
        n_jobs=1,
    )

    outer_scores = nested_result["test_score"]

    print(
        model_name,
        "outer AUC =", np.round(outer_scores, 4),
        "mean =", round(outer_scores.mean(), 4),
        "std =", round(outer_scores.std(), 4),
    )
~~~

Inner CV chọn siêu tham số; outer CV đánh giá cấu hình được chọn trên dữ liệu chưa tham gia lựa chọn. Khi so sánh nhiều mô hình, cần xác định trước các họ mô hình và search space. Nếu xem outer scores rồi liên tục thay đổi quy trình để chọn winner, việc lựa chọn giữa các họ mô hình cũng có thể tạo selection bias; một external test độc lập giúp xác nhận quyết định cuối.

## 11. Ngưỡng phân loại và chất lượng xác suất

### 11.1. Ngưỡng 0,5 không phải lúc nào cũng tối ưu

Mô hình thường cung cấp xác suất p. Dự đoán nhãn bằng ngưỡng t:

- Nếu p ≥ t, dự đoán lớp dương.
- Nếu p < t, dự đoán lớp âm.

Giảm t thường làm recall tăng và precision giảm. Tăng t thường làm precision tăng và recall giảm. Hướng thay đổi cụ thể phụ thuộc phân phối dữ liệu.

Nếu bỏ sót gian lận tốn kém, có thể chọn ngưỡng thấp hơn để tăng recall. Nếu khóa nhầm khách hàng hợp lệ gây thiệt hại lớn, có thể cần ngưỡng cao hơn. Ngưỡng cần được chọn bằng validation theo chi phí nghiệp vụ.

### 11.2. ROC-AUC không đánh giá calibration

ROC-AUC đo khả năng xếp hạng mẫu dương cao hơn mẫu âm trên nhiều ngưỡng. Nó không cho biết xác suất 0,8 có thực sự tương ứng khoảng 80% trường hợp dương hay không.

Nếu hệ thống dùng xác suất để tính rủi ro, định giá hoặc phân bổ nguồn lực, cần xem thêm:

- Log loss.
- Brier score.
- Reliability diagram.
- Calibration curve.

Logistic Regression thường có thể tạo xác suất tương đối hợp lý khi đặc tả mô hình phù hợp, nhưng không được bảo đảm hiệu chuẩn trong mọi dữ liệu. Decision Tree có xác suất theo tỷ lệ lớp tại lá và có thể chưa ổn định. Naive Bayes có thể tạo posterior quá tự tin khi giả định độc lập bị vi phạm.

### 11.3. Hiệu chuẩn xác suất

Có thể dùng CalibratedClassifierCV với phương pháp sigmoid hoặc isotonic khi có đủ dữ liệu. Calibration phải được fit trên dữ liệu validation tách biệt hoặc bên trong cross-validation; không fit calibrator trên chính dự đoán in-sample rồi báo hiệu năng xác suất.

Nếu dữ liệu có nhóm hoặc thứ tự thời gian, quy trình calibration cũng phải tôn trọng cấu trúc đó. Không dùng thông tin tương lai để hiệu chuẩn dự đoán quá khứ.

## 12. Phân tích lỗi của từng mô hình

### 12.1. Logistic Regression

Hãy xem:

- False negative có tập trung ở một nhóm phi tuyến không?
- Residual hoặc logit có quan hệ cong với đặc trưng không?
- Hệ số có đổi dấu mạnh giữa folds không?
- Đặc trưng tương quan có làm hệ số khó ổn định không?
- Ngưỡng 0,5 có phù hợp chi phí sai lầm không?

Nếu sai số có cấu trúc phi tuyến, có thể thêm spline, interaction hoặc polynomial features rồi đánh giá lại trong Pipeline.

### 12.2. Decision Tree

Hãy xem:

- Cây có quá sâu và có nhiều lá ít mẫu không?
- Kết quả có biến động mạnh khi thay seed hoặc fold không?
- Một số đặc trưng có nhiều mức làm cây ưu tiên chia không?
- Nhánh nào tạo nhiều false positive/false negative?
- Xác suất tại lá có ổn định không?

Nếu cây overfit, tăng min_samples_leaf, giảm max_depth hoặc pruning. Có thể dùng permutation importance trên validation để đánh giá mức phụ thuộc của mô hình vào từng feature; tránh diễn giải impurity importance như bằng chứng nhân quả.

### 12.3. Naive Bayes

Hãy xem:

- Phân phối của đặc trưng có phù hợp biến thể đã chọn không?
- Các đặc trưng có tương quan mạnh không?
- Xác suất có quá tự tin không?
- Lớp hiếm có đủ dữ liệu để ước lượng likelihood không?
- Với MultinomialNB, feature có thực sự không âm và có ý nghĩa count/weight không?

Nếu giả định Gaussian không phù hợp, thử biến thể khác hoặc mô hình khác. Với dữ liệu văn bản, thử MultinomialNB/BernoulliNB theo cách biểu diễn văn bản phù hợp.

### 12.4. Phân tích theo phân khúc

Không chỉ xem metric tổng thể. Có thể chia theo:

- Khu vực.
- Kênh.
- Nhóm khách hàng mới/cũ.
- Giá trị giao dịch.
- Khoảng thời gian.
- Thiết bị.

Báo số mẫu của từng phân khúc cùng metric để tránh diễn giải quá mức ở nhóm rất nhỏ. Nếu chọn phân khúc sau khi xem kết quả, cần xác nhận trên dữ liệu khác hoặc xem đó là giả thuyết mới cần kiểm định.

## 13. Diễn giải mô hình và feature importance

| Mô hình | Cách diễn giải thường dùng | Hạn chế |
| --- | --- | --- |
| Logistic Regression | Hệ số, odds ratio, xác suất | Hệ số phụ thuộc scale và các biến khác trong mô hình |
| Decision Tree | Đường đi từ gốc tới lá, điều kiện chia | Cây sâu khó đọc, cấu trúc có thể không ổn định |
| Naive Bayes | Prior, likelihood và posterior theo giả định | Độc lập có điều kiện có thể không đúng; khó giải thích tác động tổng thể khi nhiều biến |

Với Decision Tree, impurity-based feature importance có thể thiên lệch về biến liên tục hoặc biến có nhiều mức. Permutation importance trên dữ liệu validation/test độc lập thường là phép kiểm tra bổ sung hữu ích, nhưng với các biến tương quan, hoán vị một biến có thể đánh giá thấp tầm quan trọng vì biến khác thay thế được nó.

Với Logistic Regression, hệ số lớn không đồng nghĩa biến quan trọng nhất trong mọi bối cảnh. Cần xét scale, tương quan, độ bất định và thiết kế dữ liệu.

Với Naive Bayes, likelihood cao của một từ hoặc category trong lớp không chứng minh yếu tố đó gây ra lớp. Đây là thành phần của mô hình xác suất dựa trên giả định.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chọn Logistic Regression vì tên có Regression rồi dùng metric hồi quy | Đánh giá sai bài toán | Dùng metric phân loại |
| Không scale numeric cho Logistic Regression khi đơn vị chênh lệch | Tối ưu và regularization kém ổn định | Scale trong Pipeline |
| Scale dữ liệu cho Decision Tree mà không có lý do | Tăng bước tiền xử lý nhưng thường không thêm lợi ích | Giữ numeric phù hợp, tập trung kiểm soát độ sâu |
| Dùng MultinomialNB với feature âm sau StandardScaler | Vi phạm yêu cầu đầu vào không âm | Dùng count/TF-IDF phù hợp hoặc biến thể khác |
| Dùng GaussianNB cho category code như số liên tục | Tạo giả định khoảng cách/Gaussian không phù hợp | One-hot cho mô hình phù hợp hoặc CategoricalNB |
| Giả định Naive Bayes không cần kiểm tra phân phối | Likelihood sai và xác suất quá tự tin | Kiểm tra giả định, so sánh biến thể |
| Để cây phát triển không giới hạn | Overfit và variance cao | Tuning max_depth/min_samples_leaf/pruning |
| Chỉ nhìn accuracy trên dữ liệu mất cân bằng | Bỏ sót lớp hiếm | Xem precision, recall, F1, PR-AUC |
| Dùng ngưỡng 0,5 theo thói quen | Không tối ưu chi phí sai lầm | Chọn threshold trên validation |
| So sánh mô hình bằng folds khác nhau | Chênh lệch do cách chia | Dùng cùng fold assignments |
| Fit imputer/scaler trên toàn bộ dữ liệu trước CV | Data leakage | Đặt preprocessing trong Pipeline |
| Chọn mô hình theo test rồi tiếp tục tuning | Test bị dùng để ra quyết định | Nested CV hoặc external test mới |
| Coi xác suất dự đoán là đã calibrated | Ra quyết định sai theo rủi ro | Đánh giá log loss/Brier/calibration |
| Coi feature importance là nhân quả | Diễn giải quá mức | Phân biệt đóng góp dự đoán và nguyên nhân |
| Không phân tích sai số theo nhóm | Bỏ sót phân khúc có hiệu năng thấp | Báo metric và số mẫu theo nhóm |

## 15. Quy trình chọn mô hình thực tế

1. **Định nghĩa bài toán:** nhãn, đơn vị dự đoán, cutoff, lớp dương và chi phí sai lầm.
2. **Chia dữ liệu đúng:** stratified cho mẫu độc lập, group-aware cho nhóm, time-aware cho dự báo tương lai.
3. **Xây baseline:** Logistic Regression, Decision Tree nông và Naive Bayes phù hợp loại dữ liệu.
4. **Thiết kế preprocessing riêng:** scaling cho Logistic Regression, kiểm soát cây, chọn likelihood đúng cho Naive Bayes.
5. **Đặt mọi bước trong Pipeline:** imputation, encoding, scaling, model và calibration.
6. **Chọn metric trước:** ROC-AUC/PR-AUC, precision, recall, F1, log loss hoặc chi phí nghiệp vụ.
7. **So sánh trên cùng folds:** ghi điểm từng fold và độ phân tán.
8. **Tuning trong inner CV:** C cho Logistic Regression, độ phức tạp cho cây, smoothing cho Naive Bayes.
9. **Đánh giá quy trình:** nested CV hoặc external test chưa tham gia lựa chọn.
10. **Phân tích lỗi:** confusion matrix, threshold, xác suất, phân khúc và các trường hợp sai.
11. **Đánh giá vận hành:** latency, kích thước mô hình, khả năng giải thích, yêu cầu dữ liệu.
12. **Khóa mô hình cuối:** lưu preprocessing cùng estimator, schema và phiên bản dữ liệu; giám sát drift và calibration.

## 16. Bài tập tự luyện

### Bài 1 — Chọn mô hình theo giả định

Chọn mô hình nên thử đầu tiên và giải thích:

1. Dữ liệu gồm hàng chục nghìn đặc trưng bag-of-words không âm để phân loại email rác.
2. Dữ liệu có quan hệ phi tuyến theo ngưỡng và tương tác giữa số đơn và thời gian từ lần mua gần nhất.
3. Cần baseline dễ diễn giải, xác suất lớp và các đặc trưng số đã được chuẩn hóa; log-odds gần tuyến tính.
4. Dữ liệu số liên tục, cần baseline rất nhanh và chấp nhận giả định Gaussian độc lập có điều kiện.

### Bài 2 — Tính xác suất Logistic Regression

Một mô hình có:

**z = −2 + 0,5x₁ − 0,25x₂**.

Một quan sát có x₁ = 4 và x₂ = 2.

1. Tính z.
2. Tính xác suất lớp 1 theo sigmoid.
3. Với threshold 0,5, mô hình dự đoán lớp nào?

### Bài 3 — Gini impurity

Một nút có 10 mẫu: 6 mẫu lớp A và 4 mẫu lớp B.

1. Tính Gini impurity của nút.
2. Nếu chia thành hai nút con thuần nhất, weighted Gini sau chia bằng bao nhiêu?
3. Giải thích vì sao cây thích phép chia làm giảm impurity.

### Bài 4 — Naive Bayes và giả định độc lập

Một mô hình dự đoán email rác bằng hai đặc trưng:

- Có từ “khuyến mãi”.
- Có từ “giảm giá”.

Hai từ này thường xuất hiện cùng nhau.

1. Giả định nào của Naive Bayes có thể bị vi phạm?
2. Hậu quả có thể xảy ra với posterior?
3. Vì sao Naive Bayes vẫn có thể phân loại tốt dù giả định không hoàn toàn đúng?

### Bài 5 — Chọn metric

Một hệ thống phát hiện giao dịch gian lận có 1% giao dịch dương tính.

1. Vì sao accuracy không đủ?
2. Nếu bỏ sót gian lận rất đắt, metric nào cần chú ý?
3. Nếu mỗi lần chặn nhầm khách hàng hợp lệ cũng rất tốn kém, cần xem thêm metric nào?
4. Vì sao nên xem PR-AUC bên cạnh ROC-AUC?

### Bài 6 — Phát hiện leakage

Một nhóm thực hiện StandardScaler.fit_transform trên toàn bộ X, sau đó chạy cross-validation cho Logistic Regression, Decision Tree và GaussianNB.

1. Bước nào gây leakage?
2. Vì sao Decision Tree cũng không được miễn khỏi leakage chỉ vì không cần scaling?
3. Sửa quy trình như thế nào?

### Bài 7 — Đọc kết quả so sánh

Một thử nghiệm trên cùng outer folds cho kết quả:

| Mô hình | Mean ROC-AUC | Std ROC-AUC | Mean Recall |
| --- | ---: | ---: | ---: |
| Logistic Regression | 0,84 | 0,02 | 0,71 |
| Decision Tree | 0,85 | 0,06 | 0,76 |
| GaussianNB | 0,82 | 0,03 | 0,78 |

1. Mô hình nào có mean ROC-AUC cao nhất?
2. Mô hình nào có recall cao nhất?
3. Mô hình nào biến động AUC lớn nhất giữa folds?
4. Có thể kết luận Decision Tree tốt nhất trong mọi trường hợp không? Nêu ít nhất hai yếu tố cần xem thêm.

---

## 17. Đáp án tự đối chiếu

**Bài 1.**

1. **MultinomialNB** là ứng viên phù hợp cho bag-of-words không âm; Logistic Regression cũng là baseline mạnh cho dữ liệu văn bản sparse.
2. **Decision Tree** có thể học các ngưỡng và tương tác, nhưng cần kiểm soát độ sâu để tránh overfit.
3. **Logistic Regression** phù hợp với yêu cầu hệ số và xác suất khi giả định log-odds tuyến tính hợp lý.
4. **GaussianNB** là baseline nhanh cho dữ liệu liên tục nếu phân phối theo lớp và giả định độc lập có điều kiện không quá sai.

**Bài 2.**

- z = −2 + 0,5×4 − 0,25×2 = **−0,5**.
- p = 1/(1+e⁰·⁵) ≈ **0,3775**.
- Vì 0,3775 < 0,5, dự đoán **lớp 0**.

**Bài 3.**

- p(A)=0,6 và p(B)=0,4.
- Gini = 1 − (0,6² + 0,4²) = 1 − (0,36+0,16) = **0,48**.
- Nếu hai nút con thuần nhất, Gini mỗi nút bằng 0; weighted Gini bằng **0**.
- Phép chia làm giảm impurity giúp mỗi nhánh chứa các mẫu có nhãn đồng nhất hơn, từ đó tạo dự đoán rõ hơn.

**Bài 4.**

1. Giả định độc lập có điều kiện giữa các đặc trưng khi biết lớp.
2. Hai từ tương quan có thể bị tính như hai bằng chứng độc lập, khiến posterior quá tự tin.
3. Mục tiêu phân loại không đòi hỏi mọi xác suất có điều kiện phải được mô hình hóa hoàn hảo; ranking hoặc quyết định lớp vẫn có thể tốt nếu xấp xỉ đủ hữu ích.

**Bài 5.**

1. Mô hình luôn dự đoán âm đã có thể đạt gần 99% accuracy nhưng recall bằng 0.
2. **Recall** của lớp gian lận cần chú ý vì false negative rất đắt.
3. Xem **precision** để kiểm soát false positive; cân bằng bằng F1 hoặc metric theo chi phí.
4. PR-AUC tập trung vào precision-recall của lớp dương hiếm và thường cho góc nhìn hữu ích hơn khi tỷ lệ dương rất thấp.

**Bài 6.**

1. StandardScaler được fit trên toàn bộ X trước khi chia folds, nên thống kê của validation đã tham gia tiền xử lý.
2. Decision Tree không cần scaling nhưng dữ liệu đã biến đổi vẫn được tạo từ thống kê toàn bộ tập. Leakage nằm ở bước fit scaler, không phụ thuộc estimator sau đó.
3. Đặt scaler trong Pipeline của Logistic Regression. Với Decision Tree, dùng Pipeline chứa imputer và cây, không cần scaler nếu không có lý do. Với GaussianNB, đặt imputer và GaussianNB trong Pipeline. Mỗi Pipeline được truyền riêng vào cross-validation.

**Bài 7.**

1. **Decision Tree** có mean ROC-AUC cao nhất: 0,85.
2. **GaussianNB** có recall cao nhất: 0,78.
3. Decision Tree có độ lệch chuẩn AUC lớn nhất: 0,06.
4. Không. Cần xem độ phân tán, precision/false positive, calibration, độ ổn định qua thời gian, độ sâu và khả năng giải thích của cây, chi phí sai lầm và yêu cầu vận hành. Nếu bỏ sót gian lận quan trọng, recall của GaussianNB cũng cần được cân nhắc dù AUC thấp hơn.

## 18. Ghi nhớ

- **Logistic Regression** mô hình hóa log-odds tuyến tính, thường cần scaling numeric và regularization phù hợp.
- **Decision Tree** chia dữ liệu bằng ngưỡng, học được quan hệ phi tuyến/tương tác nhưng cây sâu dễ overfit và có variance cao.
- **Naive Bayes** kết hợp prior và likelihood theo giả định độc lập có điều kiện; chọn Gaussian, Multinomial, Bernoulli hoặc Categorical theo loại dữ liệu.
- Tiền xử lý phải phù hợp thuật toán: StandardScaler hữu ích cho Logistic Regression, cây thường không cần scaling, MultinomialNB cần đầu vào không âm phù hợp.
- So sánh mô hình bằng cùng dữ liệu, cùng folds, metric và quy trình không leakage.
- Tuning trong inner CV; dùng outer CV hoặc external test để đánh giá quy trình lựa chọn.
- Accuracy không đủ với lớp hiếm; xem precision, recall, PR-AUC, ROC-AUC và chi phí sai lầm.
- Xác suất dự đoán cần được kiểm tra calibration nếu dùng để ra quyết định theo rủi ro.
- Chọn mô hình theo chất lượng, độ ổn định, khả năng diễn giải và chi phí vận hành, không chỉ theo một metric.

Câu hỏi quan trọng không phải “thuật toán nào tốt nhất?”, mà là **“mô hình nào phù hợp với giả định dữ liệu, chi phí sai lầm, cách vận hành và yêu cầu tổng quát hóa của bài toán đang giải quyết?”**
