# Phân biệt training error, validation error và test error

Một mô hình học máy có thể dự đoán rất chính xác trên dữ liệu đã dùng để huấn luyện nhưng lại mắc nhiều lỗi trên dữ liệu mới. Vì vậy, đánh giá mô hình không thể chỉ nhìn vào kết quả trên tập train. Ta cần tách dữ liệu thành các phần có vai trò khác nhau để đo khả năng học từ dữ liệu đã thấy, chọn mô hình và ước lượng hiệu quả trên dữ liệu chưa từng được dùng trong quá trình lựa chọn.

Ba khái niệm cần phân biệt:

- **Training error:** sai số trên tập dữ liệu dùng để fit mô hình.
- **Validation error:** sai số trên tập dùng để so sánh mô hình và chọn siêu tham số, ngưỡng hoặc quy trình huấn luyện.
- **Test error:** sai số trên tập giữ riêng, chỉ dùng để đánh giá cuối cùng sau khi đã chốt mô hình.

Các con số này có liên quan nhưng không thay thế cho nhau. Training error cho biết mô hình khớp dữ liệu huấn luyện đến đâu. Validation error hỗ trợ quyết định mô hình nào nên chọn. Test error cung cấp một ước lượng độc lập hơn về hiệu quả trên dữ liệu mới, với điều kiện tập test đại diện cho tình huống triển khai và chưa bị dùng để điều chỉnh mô hình.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này giải thích vai trò của từng tập, cách tính sai số, cách đọc chênh lệch train–validation–test, cách chia dữ liệu phù hợp với từng loại bài toán và quy trình tránh rò rỉ dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa training error, validation error và test error.
2. Giải thích vì sao training error thường lạc quan hơn hiệu quả trên dữ liệu mới.
3. Dùng validation để chọn mô hình và siêu tham số mà không dùng test để tuning.
4. Diễn giải generalization gap giữa train và validation.
5. Chọn cách chia dữ liệu phù hợp với bài toán IID, phân nhóm hoặc chuỗi thời gian.
6. Nhận diện data leakage trong tiền xử lý, feature selection và model selection.
7. Thiết kế quy trình đánh giá bằng holdout, cross-validation và nested cross-validation.
8. Báo cáo test error cùng metric, quy mô mẫu và giới hạn của phép đánh giá.

## 1. Ba loại sai số trả lời ba câu hỏi khác nhau

### 1.1. Training error

Training error là sai số đo trên chính các mẫu đã dùng để học tham số mô hình. Với tập train gồm \(n_{train}\) mẫu và loss \(\ell\), empirical training error:

\[
\boxed{
\hat E_{train}
=\frac{1}{n_{train}}
\sum_{i=1}^{n_{train}}
\ell(y_i,\hat f(x_i))
}
\]

Nó trả lời câu hỏi: mô hình khớp dữ liệu đã nhìn thấy tốt đến mức nào?

Training error thường giảm khi tăng độ phức tạp mô hình, thêm đặc trưng hoặc huấn luyện lâu hơn. Nhưng giảm training error không tự động có nghĩa mô hình dự đoán tốt hơn trên dữ liệu mới.

Ví dụ, một cây quyết định có thể phát triển đến mức ghi nhớ từng dòng train. Khi đó training error có thể gần 0, trong khi dự đoán trên các mẫu mới kém.

### 1.2. Validation error

Validation error được tính trên tập validation, không dùng để cập nhật trực tiếp tham số trong bước fit thông thường. Nó hỗ trợ lựa chọn:

- Loại mô hình hoặc kiến trúc.
- Siêu tham số như độ sâu cây, số hàng xóm, regularization hoặc learning rate.
- Số epoch và thời điểm early stopping.
- Ngưỡng phân loại hoặc quy tắc hậu xử lý.
- Bộ đặc trưng và quy trình tiền xử lý.

Validation error trả lời câu hỏi: trong những phương án đang cân nhắc, phương án nào có vẻ hoạt động tốt hơn trên dữ liệu chưa dùng để fit?

Tuy nhiên, khi thử nhiều phương án và liên tục chọn phương án có validation error thấp nhất, ta cũng đang thích nghi với tập validation. Validation error cuối cùng có thể trở nên lạc quan do quá trình lựa chọn này.

### 1.3. Test error

Test error được tính trên tập test được giữ riêng. Tập này không tham gia:

- Fit tham số.
- Fit scaler hoặc imputer.
- Chọn đặc trưng.
- Chọn siêu tham số.
- Chọn threshold.
- Chọn checkpoint hoặc epoch tốt nhất.

Test error trả lời câu hỏi: quy trình đã chốt có hiệu quả thế nào trên một tập dữ liệu chưa được dùng để phát triển mô hình?

Test error là một ước lượng thực nghiệm, không phải bảo đảm chính xác tuyệt đối cho mọi dữ liệu tương lai. Độ tin cậy của nó phụ thuộc vào tính đại diện của test, số lượng mẫu, cách lấy mẫu và việc giữ test độc lập.

### 1.4. Bảng so sánh

| Tiêu chí | Training error | Validation error | Test error |
| --- | --- | --- | --- |
| Dữ liệu dùng để đo | Train | Validation | Test |
| Dùng fit tham số | Có, thông qua quá trình huấn luyện | Thông thường không | Không |
| Dùng chọn mô hình | Không nên dựa riêng vào nó | Có | Không |
| Dùng chọn siêu tham số | Không | Có | Không |
| Dùng báo cáo cuối | Có thể báo để chẩn đoán | Có thể báo để giải thích lựa chọn | Là kết quả đánh giá cuối |
| Rủi ro chính | Đánh giá quá lạc quan do mô hình đã thấy mẫu | Overfit validation do thử quá nhiều lựa chọn | Mất tính độc lập nếu dùng test nhiều lần |

## 2. Ví dụ trực quan về ba loại error

Giả sử có 1.000 mẫu đã được làm sạch và chia thành:

- 600 mẫu train.
- 200 mẫu validation.
- 200 mẫu test.

Một mô hình phân loại cho kết quả:

| Tập | Số dự đoán sai | Tổng mẫu | Error rate |
| --- | ---: | ---: | ---: |
| Train | 18 | 600 | 3% |
| Validation | 30 | 200 | 15% |
| Test | 32 | 200 | 16% |

Training error thấp cho thấy mô hình khớp train tốt. Validation và test error cao hơn đáng kể, cho thấy mô hình chưa khái quát hóa tốt như kết quả train gợi ý.

Chênh lệch giữa training error và validation error:

\[
\text{Generalization gap}
=\hat E_{validation}-\hat E_{train}
=0{,}15-0{,}03=0{,}12.
\]

Generalization gap trong ví dụ là 12 điểm phần trăm. Đây là dấu hiệu có thể có overfitting, nhưng cần xem thêm kích thước tập, độ khó của split, sự khác biệt phân phối và tính ổn định qua nhiều lần chia.

Test error 16% gần validation error 15%, cho thấy ước lượng validation trong ví dụ tương đối phù hợp với test. Nếu test error thấp hoặc cao hơn nhiều, cần điều tra độ biến động lấy mẫu, thay đổi phân phối hoặc việc validation chưa đại diện.

## 3. Vì sao training error không đủ?

### 3.1. Mô hình học cả tín hiệu và nhiễu

Dữ liệu thực tế chứa:

- Quy luật có thể khái quát.
- Nhiễu đo lường.
- Sai sót nhập liệu.
- Ngoại lệ.
- Mối quan hệ ngẫu nhiên chỉ xuất hiện trong mẫu train.

Mô hình quá đơn giản có thể không học đủ quy luật. Mô hình quá linh hoạt có thể ghi nhớ cả nhiễu và ngoại lệ. Training error một mình không phân biệt được hai trường hợp này.

### 3.2. Underfitting

Underfitting xảy ra khi mô hình không đủ khả năng biểu diễn cấu trúc dữ liệu hoặc chưa được huấn luyện phù hợp.

Dấu hiệu thường gặp:

- Training error cao.
- Validation error cũng cao.
- Hai loại error không chênh lệch nhiều.

Hướng xử lý có thể gồm cải thiện đặc trưng, chọn mô hình phù hợp hơn, giảm regularization quá mạnh hoặc huấn luyện đủ lâu. Cần kiểm tra xem dữ liệu và nhãn có vấn đề trước khi tăng độ phức tạp.

### 3.3. Overfitting

Overfitting xảy ra khi mô hình khớp quá sát train và không duy trì được hiệu quả trên mẫu mới.

Dấu hiệu thường gặp:

- Training error rất thấp.
- Validation error cao hơn rõ rệt.
- Training error tiếp tục giảm trong khi validation error ngừng giảm hoặc tăng.

Hướng xử lý có thể gồm regularization, giảm độ phức tạp, chọn đặc trưng hợp lý, tăng dữ liệu, data augmentation phù hợp hoặc early stopping dựa trên validation.

### 3.4. Learning curve

Learning curve theo dõi training error và validation error khi tăng số lượng mẫu train hoặc thay đổi lượng dữ liệu huấn luyện.

- Cả hai error đều cao và gần nhau: có thể mô hình đang underfit hoặc đặc trưng chưa đủ.
- Training error thấp nhưng validation error cao: có thể mô hình đang overfit.
- Khi thêm dữ liệu, validation error giảm và khoảng cách thu hẹp: dữ liệu bổ sung có thể giúp khái quát hóa.
- Cả hai đường đã ổn định: thêm dữ liệu cùng loại có thể đem lại lợi ích nhỏ; cần xem xét đặc trưng, mô hình hoặc chất lượng nhãn.

Không nên kết luận chỉ từ một biểu đồ. Learning curve phải được tạo trên các split không rò rỉ và dùng cùng metric.

## 4. Cách chia train, validation và test

### 4.1. Holdout split cho dữ liệu IID

Nếu các mẫu gần độc lập và cùng phân phối (*independent and identically distributed*, IID), có thể chia ngẫu nhiên:

~~~text
Toàn bộ dữ liệu
      |
      +---- Train       -> fit mô hình
      |
      +---- Validation  -> chọn mô hình và siêu tham số
      |
      +---- Test        -> đánh giá cuối cùng
~~~

Một tỷ lệ thường gặp là 70/15/15 hoặc 60/20/20, nhưng không có tỷ lệ cố định đúng cho mọi bài toán. Tập test và validation phải đủ lớn để metric có ý nghĩa; train phải đủ dữ liệu để học. Với dữ liệu ít, cross-validation có thể tận dụng dữ liệu hiệu quả hơn.

### 4.2. Stratified split cho phân loại

Nếu nhãn mất cân bằng, chia ngẫu nhiên thuần túy có thể tạo ra tập validation hoặc test có quá ít mẫu thuộc lớp hiếm. Stratified split giữ tỷ lệ lớp gần giống toàn bộ dữ liệu.

Stratification không giải quyết mọi vấn đề. Nếu nhiều dòng thuộc cùng một người, khách hàng, thiết bị hoặc bệnh nhân, các dòng liên quan vẫn có thể lọt vào cả train và test. Khi đó cần chia theo nhóm.

### 4.3. Group split

Nếu các mẫu có quan hệ theo một thực thể, cần bảo đảm nhóm không bị tách qua nhiều tập.

Ví dụ:

- Dự đoán cho khách hàng mới: mọi bản ghi của một customer phải thuộc cùng một tập.
- Dữ liệu từ bệnh nhân: không để ảnh hoặc lần đo của cùng bệnh nhân xuất hiện ở cả train và test nếu mục tiêu là đánh giá trên bệnh nhân mới.
- Nhận dạng thiết bị: tách theo thiết bị nếu muốn đánh giá khả năng tổng quát hóa sang thiết bị chưa thấy.

Nếu chia từng dòng ngẫu nhiên, mô hình có thể nhận diện đặc điểm riêng của thực thể đã thấy thay vì học quy luật áp dụng cho thực thể mới.

### 4.4. Time-based split cho chuỗi thời gian

Với dữ liệu có thứ tự thời gian, không shuffle tùy tiện. Dùng quá khứ để huấn luyện, giai đoạn sau để validation và giai đoạn mới nhất để test:

~~~text
Thời gian  ------------------------------------------------>
           |       TRAIN       | VALIDATION |     TEST    |
           |      quá khứ      |  kế tiếp   |   tương lai |
~~~

Ví dụ dự báo doanh số tháng 1–12 bằng dữ liệu tháng 1–9, rồi validation ở tháng 10 và test ở tháng 11–12. Không để dữ liệu tháng 12 vào train nếu mục tiêu là dự báo tháng 10.

Với dự báo cuốn chiếu, cần mô phỏng đúng thời điểm dữ liệu mới trở nên khả dụng. Mọi đặc trưng rolling, lag, thống kê và biến ngoại sinh chỉ được dùng thông tin có sẵn tại forecast origin.

## 5. Validation được dùng như thế nào?

### 5.1. Chọn siêu tham số

Giả sử cần chọn độ sâu tối đa của cây quyết định. Ta fit các mô hình với các cấu hình khác nhau trên train, rồi đo validation error:

| max_depth | Train error | Validation error |
| ---: | ---: | ---: |
| 2 | 18% | 20% |
| 4 | 10% | 14% |
| 8 | 2% | 17% |
| None | 0% | 22% |

Trong ví dụ, max_depth = 4 có validation error thấp nhất. Cây không giới hạn khớp train hoàn hảo nhưng validation error cao hơn, phù hợp với dấu hiệu overfitting.

Sau khi chọn cấu hình bằng validation, có thể fit lại mô hình với cấu hình đó trên train + validation rồi đánh giá đúng một lần trên test. Việc này sử dụng thêm dữ liệu để ước lượng tham số, nhưng không thay đổi quyết định siêu tham số đã chọn.

### 5.2. Early stopping

Với thuật toán huấn luyện qua nhiều epoch, validation error có thể giảm lúc đầu rồi tăng khi mô hình bắt đầu overfit:

- Training error thường tiếp tục giảm.
- Validation error có thể đạt cực tiểu ở một epoch rồi tăng.

Early stopping chọn checkpoint theo validation metric. Tập test không được dùng để chọn epoch tốt nhất.

### 5.3. Chọn threshold

Trong phân loại, mô hình có thể tạo xác suất hoặc score. Ngưỡng 0,5 không phải lúc nào cũng phù hợp. Nếu chọn threshold theo F1, recall hoặc chi phí nghiệp vụ, hãy chọn bằng validation hoặc cross-validation trên train.

Không điều chỉnh threshold sau khi xem test error rồi vẫn báo test đó như một đánh giá độc lập. Nếu đã dùng test để quyết định threshold, test đã tham gia model selection.

### 5.4. Overfit validation

Validation không phải nguồn dữ liệu vô hạn. Nếu thử hàng trăm mô hình và chỉ giữ mô hình có validation error nhỏ nhất, một phần kết quả tốt có thể đến từ may rủi của tập validation.

Giảm rủi ro bằng cách:

- Xác định trước không gian siêu tham số hợp lý.
- Dùng cross-validation trên train khi dữ liệu ít.
- Hạn chế số lần xem và điều chỉnh dựa trên test.
- Giữ một test cuối độc lập.
- Dùng nested cross-validation khi cần ước lượng hiệu quả của toàn bộ quy trình model selection.

## 6. Cross-validation và nested cross-validation

### 6.1. K-fold cross-validation

Chia dữ liệu thành \(K\) fold. Mỗi vòng dùng \(K-1\) fold để fit và fold còn lại để validation. Lặp \(K\) lần để mỗi fold lần lượt làm validation:

~~~mermaid
flowchart TD
    A["Chia dữ liệu thành K fold"] --> B["Vòng 1: fit K-1 fold, validate fold 1"]
    B --> C["Vòng 2: fit K-1 fold, validate fold 2"]
    C --> D["..."]
    D --> E["Vòng K: fit K-1 fold, validate fold K"]
    E --> F["Tổng hợp metric qua K vòng"]
~~~

K-fold giúp đánh giá ít phụ thuộc vào một lần chia cụ thể. Trung bình và độ lệch giữa các fold cho biết cả mức hiệu quả lẫn độ biến động.

Với dữ liệu IID, có thể dùng K-fold; với phân loại mất cân bằng, StratifiedKFold thường phù hợp hơn. Với dữ liệu theo nhóm, dùng GroupKFold hoặc cách chia nhóm tương ứng. Với chuỗi thời gian, dùng TimeSeriesSplit hoặc rolling-origin phù hợp.

### 6.2. Cross-validation không được phá vỡ cấu trúc dữ liệu

Không dùng K-fold ngẫu nhiên khi:

- Có thứ tự thời gian và mục tiêu là dự đoán tương lai.
- Nhiều mẫu của cùng thực thể có tương quan.
- Dữ liệu được thu thập theo site, thiết bị hoặc nhóm mà production sẽ gặp nhóm mới.

Fold phải mô phỏng đúng loại dữ liệu mới mà mô hình sẽ gặp khi triển khai.

### 6.3. Nested cross-validation

Khi cần đánh giá hiệu quả của cả quy trình chọn siêu tham số, có thể dùng hai vòng:

- Vòng trong: chọn siêu tham số bằng cross-validation trên phần train của vòng ngoài.
- Vòng ngoài: đánh giá cấu hình đã chọn trên fold chưa tham gia lựa chọn.

Nested cross-validation giúp giảm thiên lệch do dùng cùng một tập validation vừa để chọn cấu hình vừa để báo hiệu quả. Nó tốn tài nguyên tính toán hơn và không phải lúc nào cũng cần nếu đã có một test set độc lập, đủ lớn.

### 6.4. Quy trình sau cross-validation

Sau khi chọn cấu hình:

1. Chốt loại mô hình, đặc trưng, preprocessing và siêu tham số.
2. Fit lại trên toàn bộ dữ liệu phát triển được phép dùng.
3. Đánh giá trên test độc lập nếu có.
4. Ghi lại metric, khoảng biến động và cách chia dữ liệu.

Không chọn mô hình bằng kết quả test của từng fold nếu các kết quả đó đang được dùng để ra quyết định rồi coi trung bình đó là đánh giá cuối không thiên lệch.

## 7. Data leakage làm sai cả ba loại error

Data leakage xảy ra khi thông tin không được phép biết tại thời điểm dự đoán lọt vào quá trình huấn luyện hoặc đánh giá.

### 7.1. Fit preprocessing trên toàn bộ dữ liệu

Ví dụ sai: tính mean và standard deviation từ toàn bộ dữ liệu gồm cả validation/test, sau đó mới chia tập và huấn luyện.

Scaler đã sử dụng thông tin phân phối từ các tập giữ riêng. Dù không dùng nhãn test, đây vẫn là một dạng leakage trong quy trình đánh giá nghiêm ngặt.

Cách đúng: fit scaler hoặc imputer trên train, rồi chỉ transform validation/test bằng tham số đã fit.

### 7.2. Feature selection trước khi chia tập

Nếu chọn đặc trưng dựa trên tương quan với target của toàn bộ dữ liệu rồi mới chia train/test, nhãn test đã ảnh hưởng đến lựa chọn đặc trưng. Test error sau đó không còn độc lập.

Feature selection phải nằm bên trong pipeline được fit riêng ở mỗi fold hoặc chỉ được thực hiện bằng dữ liệu train.

### 7.3. Trùng lặp hoặc mẫu liên quan qua các tập

Ảnh gần như giống nhau, bản ghi của cùng người hoặc các cửa sổ thời gian chồng lấn có thể xuất hiện ở cả train và test. Mô hình có thể ghi nhớ nội dung gần trùng, làm test error thấp giả tạo.

Cần kiểm tra duplicate, group ID và cách tạo mẫu trước khi chia tập.

### 7.4. Target leakage

Một đặc trưng có thể chứa thông tin chỉ xuất hiện sau khi kết quả cần dự đoán đã xảy ra.

Ví dụ: dự đoán khách hàng có rời bỏ trong tháng tới nhưng dùng cột ngày hủy tài khoản, hoặc dự đoán bệnh trước chẩn đoán nhưng dùng kết quả xét nghiệm chỉ có sau chẩn đoán.

Mỗi đặc trưng phải được xem xét theo thời điểm sẵn có trong quy trình thực tế.

### 7.5. Leakage trong chuỗi thời gian

Các nguồn leakage thường gặp:

- Rolling mean không shift nên chứa target hiện tại.
- Dùng thống kê tính trên toàn bộ chuỗi trước khi chia thời gian.
- Dùng giá trị ngoại sinh thực tế của tương lai dù tại thời điểm dự báo chưa biết.
- Dùng dữ liệu đã được hiệu chỉnh sau này để mô phỏng dự báo lịch sử.

Hãy tạo đặc trưng theo từng forecast origin hoặc bảo đảm mọi phép biến đổi chỉ dựa trên quá khứ.

## 8. Ví dụ Python: train, validation và test cho phân loại

Ví dụ dùng dữ liệu phân loại có các đặc trưng số và nhãn nhị phân. Ta chia test trước, sau đó tách validation từ phần còn lại. Scaler và Logistic Regression được đặt trong pipeline để preprocessing chỉ fit trên train.

### 8.1. Chia dữ liệu

~~~python
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=2000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.75, 0.25],
    random_state=42,
)

# Giữ test độc lập ngay từ đầu.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

# Tách validation từ phần phát triển: 60% train, 20% validation,
# 20% test trên toàn bộ dữ liệu.
X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=42,
)
~~~

Stratify giữ tỷ lệ lớp gần tương tự giữa các tập. Ví dụ này giả định các mẫu IID; nếu dữ liệu có nhóm hoặc thứ tự thời gian, phải thay bằng group split hoặc time-based split.

### 8.2. Chọn regularization bằng validation

~~~python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score

candidate_C = [0.01, 0.1, 1.0, 10.0]
validation_results = []

for C in candidate_C:
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=C, max_iter=2000),
    )
    model.fit(X_train, y_train)
    valid_pred = model.predict(X_valid)
    valid_error = 1 - accuracy_score(y_valid, valid_pred)

    validation_results.append((C, valid_error))

best_C, best_validation_error = min(
    validation_results,
    key=lambda row: row[1],
)

print("Validation results:", validation_results)
print("Selected C:", best_C)
~~~

Chỉ validation error được dùng để chọn C. Không xem test trong vòng lặp tuning.

### 8.3. Fit lại và đánh giá test một lần

Sau khi chốt C, có thể gộp train và validation để fit lại mô hình cuối. Test vẫn chưa được dùng:

~~~python
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)

X_train_valid = np.concatenate([X_train, X_valid], axis=0)
y_train_valid = np.concatenate([y_train, y_valid], axis=0)

final_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(C=best_C, max_iter=2000),
)
final_model.fit(X_train_valid, y_train_valid)

test_pred = final_model.predict(X_test)
test_error = 1 - accuracy_score(y_test, test_pred)

print("Test error:", test_error)
print(confusion_matrix(y_test, test_pred))
print(classification_report(y_test, test_pred))
~~~

Test error được tính sau khi đã chốt quy trình. Nếu tiếp tục điều chỉnh mô hình dựa trên kết quả test, test đã trở thành một phần của model selection; khi đó cần một tập đánh giá độc lập mới để có ước lượng cuối.

## 9. Chọn metric và diễn giải error

### 9.1. Classification error

Classification error rate:

\[
\text{Error rate}
=\frac{\text{số dự đoán sai}}{\text{tổng số mẫu}}.
\]

Accuracy bằng \(1-\text{Error rate}\) trong phân loại một nhãn. Với dữ liệu mất cân bằng, accuracy có thể che giấu việc mô hình bỏ sót lớp hiếm. Hãy xem thêm precision, recall, F1, confusion matrix, ROC-AUC hoặc PR-AUC tùy mục tiêu.

### 9.2. Regression error

Mean Absolute Error:

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

Mean Squared Error:

\[
MSE=\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2.
\]

RMSE là căn bậc hai của MSE và có cùng đơn vị với target. MAE ít nhạy với sai số rất lớn hơn MSE; lựa chọn metric phải phù hợp chi phí sai lầm của bài toán.

### 9.3. Cùng một metric cho các tập

Khi so sánh training, validation và test error, dùng cùng metric và cùng quy tắc tính. Không so training accuracy với validation F1 rồi gọi chênh lệch đó là generalization gap.

Nếu metric có ngưỡng, chẳng hạn F1 hoặc error rate, threshold phải được chốt bằng validation trước khi tính test metric.

### 9.4. Test error và bất định lấy mẫu

Test error phụ thuộc mẫu test cụ thể. Với test nhỏ, chỉ một vài dự đoán thay đổi có thể làm metric biến động mạnh. Nên báo:

- Số mẫu test.
- Phân phối lớp hoặc phạm vi target.
- Cách chia dữ liệu và random seed nếu có.
- Metric chính và metric bổ sung.
- Khoảng tin cậy hoặc độ biến động khi phù hợp.

Một test error đơn lẻ không chứng minh mô hình sẽ đạt đúng mức đó trên mọi nhóm người dùng, giai đoạn hoặc môi trường triển khai.

## 10. Quy trình đánh giá tổng thể

~~~mermaid
flowchart TD
    A["Xác định mục tiêu và metric"] --> B["Kiểm tra đơn vị mẫu, nhóm và thời gian"]
    B --> C["Chia train / validation / test"]
    C --> D["Fit preprocessing và mô hình trên train"]
    D --> E["Đo training error"]
    D --> F["Đo validation error"]
    F --> G["Chọn mô hình, siêu tham số và threshold"]
    G --> H["Chốt toàn bộ quy trình"]
    H --> I["Fit lại trên train + validation nếu phù hợp"]
    I --> J["Đo test error một lần"]
    J --> K["Báo cáo metric, quy mô mẫu và giới hạn"]
~~~

Checklist trước khi báo cáo:

1. Train, validation và test có đúng vai trò không?
2. Cách chia có mô phỏng dữ liệu mới trong production không?
3. Có nhóm hoặc thời gian cần giữ riêng không?
4. Preprocessing và feature selection có fit chỉ trên train trong mỗi fold không?
5. Validation có được dùng nhất quán cho model selection không?
6. Test có bị xem hoặc dùng để điều chỉnh trước khi chốt không?
7. Metric có phù hợp với chi phí sai lầm và mất cân bằng lớp không?
8. Đã xem confusion matrix hoặc residual thay vì chỉ một số tổng hợp chưa?
9. Có báo số lượng mẫu và độ biến động của metric không?
10. Có ghi lại phiên bản dữ liệu, split, pipeline và cấu hình mô hình không?

## 11. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Phân biệt ba error

Một mô hình phân loại có:

- Training error: 4%.
- Validation error: 13%.
- Test error: 14%.

a. Mỗi con số trả lời câu hỏi nào?

b. Chênh lệch train–validation là bao nhiêu điểm phần trăm?

c. Kết quả gợi ý điều gì về khả năng khái quát hóa?

### Bài 2 — Chọn siêu tham số

Ba mô hình có validation error lần lượt là 12%, 9% và 11%. Sau khi chọn mô hình thứ hai, một thành viên muốn đổi siêu tham số vì test error của mô hình đó là 15%.

a. Vì sao không nên tiếp tục tuning trên test?

b. Nên dùng tập nào để thử siêu tham số mới?

c. Nếu đã điều chỉnh dựa trên test, cần làm gì để có đánh giá cuối độc lập?

### Bài 3 — Nhận diện overfitting và underfitting

Trường hợp A có train error 25%, validation error 27%. Trường hợp B có train error 1%, validation error 22%.

a. Trường hợp nào có dấu hiệu underfitting?

b. Trường hợp nào có dấu hiệu overfitting?

c. Nêu một hướng xử lý cho mỗi trường hợp.

### Bài 4 — Chọn cách chia dữ liệu

Một bộ dữ liệu gồm nhiều bản ghi của cùng khách hàng. Mục tiêu là dự đoán hành vi của khách hàng chưa từng xuất hiện.

a. Vì sao random split theo từng dòng có thể gây sai lệch?

b. Nên dùng cách chia nào?

c. Nếu mục tiêu đổi thành dự đoán lần mua tiếp theo của khách hàng đã biết, cách đánh giá có thể thay đổi thế nào?

### Bài 5 — Phát hiện leakage

Một pipeline tính mean của toàn bộ cột số trước khi chia train/test, sau đó dùng giá trị mean đó để điền missing cho cả hai tập.

a. Đây có phải leakage không?

b. Cách làm đúng là gì?

c. Vì sao đặt imputer trong pipeline giúp cross-validation an toàn hơn?

### Bài 6 — Diễn giải test error

Test gồm 40 mẫu và mô hình dự đoán sai 6 mẫu.

a. Tính test error rate.

b. Nếu đổi đúng hai dự đoán từ sai thành đúng, error rate mới là bao nhiêu?

c. Vì sao cần thận trọng khi kết luận từ test nhỏ?

### Gợi ý tự đối chiếu

**Bài 1.** a. Train đo mức khớp dữ liệu huấn luyện; validation hỗ trợ chọn mô hình; test đánh giá cuối trên dữ liệu giữ riêng. b. \(13\%-4\%=9\) điểm phần trăm. c. Khoảng cách đáng kể gợi ý overfitting hoặc khác biệt phân phối; test gần validation củng cố rằng validation đã phản ánh tương đối tốt hiệu quả trong ví dụ.

**Bài 2.** a. Test phải giữ độc lập; tuning theo test làm test tham gia model selection. b. Dùng validation hoặc cross-validation trên dữ liệu phát triển. c. Cần một tập test mới chưa được dùng để lựa chọn, nếu muốn có ước lượng cuối độc lập.

**Bài 3.** a. A có cả train và validation error cao, gợi ý underfitting. b. B có train error rất thấp nhưng validation error cao, gợi ý overfitting. c. A: cải thiện đặc trưng hoặc dùng mô hình đủ linh hoạt hơn; B: regularization, giảm độ phức tạp, early stopping hoặc tăng dữ liệu phù hợp.

**Bài 4.** a. Bản ghi cùng khách hàng có thể lọt vào cả train và test, khiến mô hình đã thấy đặc điểm riêng của khách hàng test. b. Group split theo customer ID. c. Có thể dùng time-based split theo từng khách hàng hoặc toàn hệ thống, bảo đảm chỉ dùng lịch sử có trước thời điểm dự báo.

**Bài 5.** a. Có; mean đã dùng thông tin phân phối của test. b. Chia dữ liệu trước, fit imputer trên train rồi transform validation/test. c. Pipeline fit lại imputer bên trong từng training fold, tránh dùng thông tin của fold validation khi tiền xử lý.

**Bài 6.** a. \(6/40=0{,}15=15\%\). b. \(4/40=0{,}10=10\%\). c. Mỗi mẫu có ảnh hưởng lớn đến tỷ lệ lỗi; test nhỏ có độ bất định cao và có thể không đại diện cho phân phối triển khai.

## Tổng kết

Training error đo mức mô hình khớp dữ liệu đã dùng để fit. Validation error hỗ trợ lựa chọn mô hình, siêu tham số, threshold và checkpoint. Test error đánh giá cuối cùng trên dữ liệu được giữ riêng, sau khi quy trình đã chốt. Chênh lệch train–validation giúp nhận diện underfitting hoặc overfitting, nhưng cần xem cả cách chia, quy mô mẫu và phân phối dữ liệu. Holdout, cross-validation, group split và time-based split phải được chọn theo cấu trúc dữ liệu và mục tiêu triển khai. Preprocessing, feature selection và model selection đều phải tránh leakage. Một báo cáo đáng tin cậy nêu rõ metric, số mẫu, quy trình chia và giới hạn của test error.
