# So sánh hồi quy tuyến tính với baseline và mô hình phi tuyến

Khi giải một bài toán dự đoán giá trị số, **hồi quy tuyến tính (Linear Regression)** thường là một mô hình đầu tiên đáng thử: dễ huấn luyện, có thể diễn giải qua hệ số và tạo một mốc so sánh rõ ràng. Tuy nhiên, một mô hình phức tạp hơn không tự động tốt hơn, còn một đường hồi quy thẳng không phải lúc nào cũng mô tả được quan hệ trong dữ liệu. Cần đặt Linear Regression cạnh **baseline đơn giản** và **mô hình phi tuyến**, đánh giá chúng trên cùng một quy trình dữ liệu và cùng tiêu chí.

Trong module AI_MACHINE_LEARNING, việc so sánh này giúp chuyển bài toán thực tế thành bài toán hồi quy, chuẩn bị dữ liệu và đặc trưng, huấn luyện mô hình cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa. Một baseline yếu có thể khiến mô hình trông tốt hơn thực tế; một phép chia dữ liệu sai có thể khiến cả mô hình tuyến tính lẫn phi tuyến đạt điểm cao giả tạo.

Sau bài học, người học có thể:

1. Xây dựng baseline phù hợp cho bài toán hồi quy và giải thích vì sao phải có baseline.
2. Mô tả Linear Regression, hàm mất mát bình phương và ý nghĩa của hệ số.
3. Nhận diện quan hệ phi tuyến và chọn một số mô hình phi tuyến phù hợp.
4. So sánh mô hình bằng MAE, RMSE, \(R^2\), cross-validation và tập test độc lập.
5. Đọc phần dư để tìm dấu hiệu sai dạng hàm, phương sai thay đổi và điểm ảnh hưởng mạnh.
6. Cân nhắc độ phức tạp, khả năng diễn giải, chi phí suy luận và khả năng ngoại suy.
7. Tránh data leakage, điều chỉnh mô hình quá mức trên validation và so sánh các mô hình bằng những quy trình không công bằng.

## 1. Bắt đầu từ bài toán hồi quy và câu hỏi cần trả lời

Giả sử một nền tảng học tập muốn dự đoán **số điểm cuối khóa** của học viên dựa trên thông tin có sẵn tại một mốc xác định. Một số đặc trưng có thể gồm:

- Số phút học trong bảy ngày đầu.
- Số phiên học và số bài luyện tập đã hoàn thành tại thời điểm dự đoán.
- Điểm các bài kiểm tra giữa kỳ đã có.
- Loại khóa học và hình thức học.

Nhãn mục tiêu \(y\) là một giá trị số, chẳng hạn điểm cuối khóa. Câu hỏi không chỉ là mô hình nào tạo được đường khớp tốt trên dữ liệu đã có, mà còn là:

- Mô hình có dự đoán tốt cho học viên chưa thấy không?
- Nó có cải thiện đủ nhiều so với một dự đoán đơn giản không?
- Sai số lớn xuất hiện ở nhóm hoặc vùng giá trị nào?
- Mô hình có dùng được tại đúng thời điểm cần dự đoán không?
- Mức tăng hiệu quả có xứng đáng với chi phí và độ phức tạp không?

**Baseline → Linear Regression → mô hình phi tuyến** là một thứ tự so sánh hữu ích. Baseline cho biết mức hiệu quả tối thiểu cần vượt qua; mô hình tuyến tính tạo mốc có cấu trúc đơn giản; mô hình phi tuyến kiểm tra xem dữ liệu có chứa quan hệ phức tạp mà đường tuyến tính chưa mô tả được hay không.

## 2. Baseline: mốc so sánh trước khi dùng mô hình

**Baseline** là một quy tắc dự đoán đơn giản, được xây dựng để trả lời: nếu không dùng mô hình phức tạp, ta dự đoán được đến mức nào? Baseline không nhất thiết phải thông minh; nó phải **hợp lý, rõ ràng và được đánh giá công bằng**.

### 2.1. Baseline trung bình

Với tập huấn luyện gồm \(n\) giá trị mục tiêu, baseline trung bình dự đoán:

\[
\hat y_i=\bar y_{\mathrm{train}}
=\frac{1}{n}\sum_{i=1}^{n}y_i.
\]

Mọi quan sát mới đều nhận cùng một dự đoán là trung bình của nhãn trong phần train. Đây là baseline tự nhiên cho nhiều bài toán hồi quy khi dùng squared error.

**Không tính trung bình từ toàn bộ dữ liệu trước khi chia train/test.** Nếu dùng nhãn test để tính \(\bar y\), thông tin của test đã lọt vào baseline và kết quả đánh giá không còn độc lập.

### 2.2. Baseline trung vị

Nếu dùng MAE làm tiêu chí chính, dự đoán trung vị thường là baseline phù hợp:

\[
\hat y_i=\operatorname{median}(y_{\mathrm{train}}).
\]

Trung vị ít bị một số giá trị mục tiêu cực đoan chi phối hơn trung bình. Có thể thử cả hai baseline rồi chọn cách phù hợp với metric và nghiệp vụ, nhưng việc lựa chọn cũng cần dựa trên train/validation, không dùng test để điều chỉnh.

### 2.3. Baseline theo nghiệp vụ

Trong một số bài toán, baseline có thể dùng quy tắc sẵn có:

- Dự đoán giá nhà bằng median của khu vực hoặc phân khúc tương tự.
- Dự đoán doanh số kỳ tới bằng doanh số kỳ gần nhất hoặc trung bình các kỳ trước.
- Dự đoán thời lượng xử lý bằng median lịch sử của loại yêu cầu.
- Dự đoán điểm bằng điểm giữa kỳ hiện có, nếu đó là thông tin thực sự sẵn tại thời điểm dự đoán.

Baseline nghiệp vụ có thể mạnh hơn baseline hằng số. Khi dữ liệu có thời gian, cần tránh dùng giá trị tương lai để tạo baseline. Với chuỗi thời gian, cách chia và baseline phải tôn trọng thứ tự thời gian.

### 2.4. Vì sao baseline quan trọng?

Giả sử mô hình đạt MAE là 8 điểm. Con số này chưa nói lên nhiều điều nếu chưa biết baseline đạt MAE 7 hay 15. Nếu baseline đã đạt MAE 7, mô hình phức tạp đang làm kết quả xấu hơn. Nếu baseline đạt MAE 15, mô hình đã cải thiện đáng kể.

Baseline giúp:

- Phát hiện mô hình không tạo ra giá trị gia tăng.
- Kiểm tra pipeline có lỗi nghiêm trọng hay không.
- Định lượng mức cải thiện so với quy tắc đơn giản.
- Tránh triển khai mô hình phức tạp chỉ vì nó có vẻ hiện đại.

## 3. Hồi quy tuyến tính (Linear Regression)

Với \(p\) đặc trưng, mô hình tuyến tính có dạng:

\[
\hat y=\beta_0+\beta_1x_1+\beta_2x_2+\cdots+\beta_px_p.
\]

Trong đó:

- \(\beta_0\) là intercept (hệ số chặn).
- \(\beta_j\) là hệ số gắn với đặc trưng \(x_j\).
- \(\hat y\) là giá trị dự đoán.

Mô hình học các hệ số bằng cách tối thiểu hóa tổng bình phương sai số (Ordinary Least Squares — OLS):

\[
\min_{\beta_0,\ldots,\beta_p}
\sum_{i=1}^{n}(y_i-\hat y_i)^2.
\]

Vì bình phương sai số phạt mạnh các lỗi lớn, OLS nhạy với ngoại lệ của nhãn. Khi có điểm mục tiêu cực đoan hoặc phương sai thay đổi, cần kiểm tra phần dư và cân nhắc metric, biến đổi hoặc phương pháp khác.

### 3.1. “Tuyến tính” có nghĩa gì?

Linear Regression **tuyến tính theo các hệ số**. Điều đó không bắt buộc mọi đặc trưng đầu vào phải là biến gốc hoặc quan hệ giữa \(x\) và \(y\) phải là một đường thẳng theo từng biến ban đầu.

Ví dụ:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2
\]

vẫn là mô hình tuyến tính theo \(\beta_0,\beta_1,\beta_2\), dù đường biểu diễn theo \(x\) là đường cong. Các biến đổi như log, polynomial features và interaction terms có thể giúp Linear Regression mô tả quan hệ phức tạp hơn mà vẫn giữ cách ước lượng tuyến tính theo tham số.

### 3.2. Diễn giải hệ số

Trong mô hình tuyến tính nhiều biến, \(\beta_j\) biểu diễn mức thay đổi dự đoán của \(y\) khi \(x_j\) tăng một đơn vị, **giữ các đặc trưng khác cố định**.

Ví dụ, nếu hệ số của `study_minutes` là 0,08, mô hình dự đoán điểm tăng 0,08 đơn vị khi số phút học tăng một phút, với các đặc trưng khác không đổi. Đây là cách diễn giải của mô hình, **không chứng minh** tăng một phút học gây ra tăng điểm đúng 0,08.

Hệ số phụ thuộc vào đơn vị đo. Một đặc trưng tính theo phút và một đặc trưng tính theo giờ có thể có hệ số khác độ lớn chỉ vì khác đơn vị. Khi so sánh độ lớn hệ số, cần xem việc chuẩn hóa, tương quan giữa các biến và mục tiêu diễn giải.

### 3.3. Ưu điểm và giới hạn

**Ưu điểm:**

- Dễ huấn luyện, dự đoán nhanh và thường cần ít tài nguyên.
- Hệ số tạo ra một cách giải thích tương đối trực tiếp.
- Là baseline mô hình mạnh và hữu ích cho nhiều bài toán.
- Có thể kết hợp regularization như Ridge để giảm độ lớn hệ số và xử lý một phần vấn đề đa cộng tuyến.

**Giới hạn:**

- Không tự mô tả tốt quan hệ cong hoặc tương tác nếu chưa tạo đặc trưng tương ứng.
- Nhạy với ngoại lệ của nhãn khi dùng bình phương sai số.
- Các đặc trưng tương quan mạnh có thể khiến hệ số không ổn định.
- Dễ ngoại suy thành giá trị không hợp lý nếu dùng ngoài miền dữ liệu huấn luyện.

## 4. Mô hình phi tuyến (Nonlinear Models)

Mô hình phi tuyến có thể biểu diễn quan hệ phức tạp hơn giữa đặc trưng và nhãn. Không phải mọi mô hình phi tuyến đều dùng cùng một cơ chế; một số tạo đường cong trơn, một số chia không gian thành vùng, một số kết hợp nhiều mô hình yếu.

### 4.1. Polynomial Regression

Polynomial Regression thêm các lũy thừa của đặc trưng:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2+\cdots+\beta_dx^d.
\]

Mô hình vẫn tuyến tính theo hệ số nhưng có thể mô tả đường cong theo biến gốc. Bậc \(d\) càng cao, khả năng uốn cong càng lớn, nhưng nguy cơ overfitting cũng tăng. Nên chọn bậc bằng cross-validation và đặt phép tạo đặc trưng trong pipeline.

### 4.2. Decision Tree Regression

Decision Tree chia dữ liệu thành các vùng dựa trên điều kiện của đặc trưng. Mỗi vùng thường dự đoán bằng một giá trị trung bình nhãn của các mẫu train trong vùng đó.

Ưu điểm là dễ biểu diễn tương tác và quan hệ phi tuyến, ít yêu cầu chuẩn hóa. Cây quá sâu có thể ghi nhớ dữ liệu train; giới hạn max_depth, min_samples_leaf và các siêu tham số khác giúp kiểm soát độ phức tạp.

### 4.3. Random Forest Regression

Random Forest huấn luyện nhiều cây trên các mẫu bootstrap và tập đặc trưng ngẫu nhiên, rồi lấy trung bình dự đoán. Cách kết hợp này thường giảm phương sai so với một cây đơn lẻ và học được quan hệ phi tuyến, tương tác.

Đổi lại, mô hình khó diễn giải trực tiếp như một hệ số tuyến tính, tốn tài nguyên hơn và thường không ngoại suy tốt ngoài miền giá trị đã thấy. Feature importance cũng cần được đọc thận trọng, nhất là khi các đặc trưng tương quan.

### 4.4. Gradient Boosting Regression

Gradient Boosting xây dựng các mô hình nối tiếp; mỗi bước cố gắng cải thiện lỗi còn lại theo hàm mục tiêu. Các biến thể như HistGradientBoostingRegressor có thể mô hình hóa quan hệ phi tuyến mạnh trên dữ liệu dạng bảng.

Mô hình có nhiều siêu tham số: learning rate, số vòng boosting, độ sâu/số lá, regularization. Điều chỉnh quá nhiều có thể overfit vào validation. Cần tìm kiếm có giới hạn và đánh giá độc lập.

### 4.5. k-Nearest Neighbors và Support Vector Regression

- **k-Nearest Neighbors Regression (kNN):** dự đoán từ nhãn của các điểm gần nhất. Nhạy với thang đo và mật độ dữ liệu; thường cần chuẩn hóa.
- **Support Vector Regression (SVR):** dùng hàm kernel để mô tả quan hệ phi tuyến. Có thể hiệu quả với dữ liệu vừa phải nhưng nhạy với tham số và scale, và tốn chi phí khi dữ liệu lớn.

Không cần thử mọi họ mô hình. Chọn một số ứng viên có lý do dựa trên kích thước dữ liệu, cấu trúc quan hệ, yêu cầu giải thích và ngân sách tính toán.

## 5. Ví dụ tính tay: baseline và Linear Regression

Xét dữ liệu giả lập có một đặc trưng \(x\) và nhãn \(y\):

| Quan sát | \(x\) | \(y\) |
| --- | ---: | ---: |
| 1 | 1 | 3 |
| 2 | 2 | 5 |
| 3 | 3 | 7 |
| 4 | 4 | 9 |

Ta thấy dữ liệu tuân theo quan hệ:

\[
y=1+2x.
\]

### 5.1. Baseline trung bình

Trung bình nhãn là:

\[
\bar y=\frac{3+5+7+9}{4}=6.
\]

Baseline dự đoán 6 cho cả bốn quan sát. Sai số tuyệt đối lần lượt là 3, 1, 1, 3:

\[
MAE=\frac{3+1+1+3}{4}=2.
\]

Sai số bình phương là 9, 1, 1, 9:

\[
MSE=\frac{9+1+1+9}{4}=5,\qquad RMSE=\sqrt 5\approx2{,}236.
\]

### 5.2. Linear Regression

OLS tìm được intercept bằng 1 và hệ số của \(x\) bằng 2:

\[
\hat y=1+2x.
\]

Dự đoán lần lượt là 3, 5, 7, 9; sai số bằng 0 trên cả bốn quan sát. Vì vậy MAE, RMSE đều bằng 0 và \(R^2=1\) **trên chính dữ liệu minh họa này**.

Điều đó không chứng minh mô hình sẽ dự đoán hoàn hảo dữ liệu mới. Ví dụ quá nhỏ và được tạo đúng theo đường thẳng; trong dự án thật, cần tách dữ liệu, kiểm tra nhiễu, sai số đo, nhóm và thời gian.

### 5.3. Khi quan hệ cong

Nếu nhãn có dạng gần \(y=x^2\), một đường thẳng có thể chỉ xấp xỉ xu hướng và để lại phần dư có cấu trúc. Polynomial Regression, cây hoặc mô hình boosting có thể mô tả độ cong tốt hơn. Tuy nhiên, nếu dữ liệu ít, mô hình phức tạp có thể học cả nhiễu; phải xem hiệu năng trên các fold và dữ liệu chưa thấy.

## 6. Chọn metric để so sánh hồi quy

Không nên chỉ dùng một con số mà không hiểu nó đo gì. Ba metric phổ biến:

### 6.1. Mean Absolute Error (MAE)

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

MAE là độ lớn sai số tuyệt đối trung bình, cùng đơn vị với nhãn. Ví dụ MAE 4,2 điểm có thể diễn giải là dự đoán lệch trung bình khoảng 4,2 điểm theo độ lớn tuyệt đối. MAE ít nhạy với một số sai số rất lớn hơn RMSE.

### 6.2. Root Mean Squared Error (RMSE)

\[
RMSE=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}.
\]

RMSE cũng cùng đơn vị với nhãn nhưng phạt lỗi lớn mạnh hơn do bình phương sai số. Nếu một số dự đoán sai rất xa gây hậu quả cao, RMSE giúp làm nổi bật chúng.

### 6.3. Coefficient of determination (\(R^2\))

\[
R^2=1-
\frac{\sum_i(y_i-\hat y_i)^2}
{\sum_i(y_i-\bar y)^2}.
\]

\(R^2\) so sánh tổng bình phương sai số của mô hình với mốc dự đoán bằng trung bình của tập đang được đánh giá:

- \(R^2=1\): dự đoán khớp hoàn toàn.
- \(R^2=0\): tổng bình phương sai số bằng mốc trung bình của tập đánh giá.
- \(R^2<0\): mô hình còn tệ hơn mốc trung bình đó theo squared error.

Trên test, \(R^2\) có thể âm; đây không phải lỗi tính toán. \(R^2\) cao cũng không tự chứng minh mô hình có sai số nhỏ theo đơn vị nghiệp vụ hoặc dự đoán tốt ở mọi nhóm.

### 6.4. Chọn metric theo chi phí

| Tình huống | Ưu tiên xem | Lý do |
| --- | --- | --- |
| Sai số tuyệt đối dễ diễn giải | MAE | Cùng đơn vị nhãn, ít nhạy hơn RMSE với lỗi rất lớn |
| Lỗi rất lớn đặc biệt tốn kém | RMSE | Phạt mạnh sai số lớn |
| So sánh mức giải thích biến thiên | \(R^2\) | Có mốc so sánh theo tổng bình phương sai số |
| Phân phối nhãn lệch, có ngoại lệ | MAE, median absolute error và phân tích quantile | Tránh chỉ nhìn metric bị vài điểm chi phối |
| Quyết định có ngưỡng hoặc chi phí riêng | Expected cost theo nghiệp vụ | Đo tác động thực tế của dự đoán |

Metric cần được chọn trước khi xem kết quả cuối. Nếu dùng MAE làm tiêu chí chính, vẫn nên xem RMSE và phân phối sai số để phát hiện một số lỗi rất lớn bị che khuất.

## 7. So sánh công bằng: cùng dữ liệu, cùng folds, cùng metric

Một so sánh chỉ có ý nghĩa khi các mô hình được đánh giá trên cùng điều kiện:

1. Cùng định nghĩa nhãn và cùng cửa sổ thời gian tạo đặc trưng.
2. Cùng train/validation/test hoặc cùng folds.
3. Cùng metric và cùng quy tắc xử lý giá trị thiếu.
4. Mọi preprocessing được fit chỉ trên phần train tương ứng.
5. Siêu tham số được điều chỉnh trong phạm vi đã định, không dùng test để chọn.

### 7.1. Train/validation/test

- **Train:** fit hệ số hoặc tham số mô hình.
- **Validation:** so sánh mô hình, chọn siêu tham số và quyết định cấu hình.
- **Test:** đánh giá cuối cùng trên dữ liệu chưa tham gia quyết định.

Nếu dữ liệu ít, cross-validation có thể thay cho một validation holdout đơn giản trong giai đoạn phát triển. Nhưng vẫn cần một test độc lập hoặc nested CV để có ước lượng cuối đáng tin cậy.

### 7.2. Cross-validation

Trong \(K\)-fold CV, mỗi mô hình được fit \(K\) lần trên các tập train fold khác nhau và đánh giá trên fold còn lại. So sánh trên cùng folds giúp giảm biến động do mỗi mô hình tình cờ nhận một cách chia khác nhau.

Nên báo cáo **mean và độ phân tán** của metric qua các fold, không chỉ một giá trị trung bình. Chênh lệch nhỏ hơn độ biến động giữa folds có thể không đủ để khẳng định một mô hình tốt hơn rõ rệt.

### 7.3. Dữ liệu có nhóm hoặc thời gian

Random split không phải lúc nào cũng đúng:

- Nếu một học viên có nhiều dòng, GroupKFold/GroupShuffleSplit có thể giữ toàn bộ dòng của học viên trong cùng một phía khi mục tiêu là dự đoán cho người mới.
- Nếu dự đoán tương lai, dùng time-based split; train ở quá khứ và test ở giai đoạn sau.
- Nếu dự đoán cho cohort mới, tách theo cohort.

Không nên dùng group split nếu mục tiêu thật là dự đoán sự kiện tương lai của **chính người đã có lịch sử**, nhưng khi đó cần time split và chỉ dùng lịch sử có sẵn. Cách chia phải mô phỏng đúng môi trường triển khai.

### 7.4. Nested cross-validation khi vừa chọn mô hình vừa điều chỉnh siêu tham số

Nếu dùng CV để chọn giữa nhiều mô hình, thử nhiều cấu hình hoặc điều chỉnh siêu tham số, điểm tốt nhất của chính quá trình tìm kiếm có thể lạc quan vì ta đã chọn cấu hình dựa trên kết quả validation. **Nested CV** dùng hai vòng: inner CV chọn mô hình/cấu hình trên phần train của outer fold; outer fold đánh giá quy trình đã chọn trên dữ liệu chưa tham gia lựa chọn. Khi có test độc lập được giữ kín đến cuối, test đó cũng có thể dùng để đánh giá cuối cùng. Cả hai vòng phải tuân thủ group split hoặc time split nếu cấu trúc dữ liệu yêu cầu.

## 8. Đọc phần dư để hiểu mô hình sai ở đâu

Phần dư (residual) của quan sát \(i\):

\[
e_i=y_i-\hat y_i.
\]

Phần dư dương nghĩa là mô hình dự đoán thấp hơn thực tế; phần dư âm nghĩa là dự đoán cao hơn thực tế.

### 8.1. Residual vs fitted plot

Vẽ phần dư theo giá trị dự đoán giúp nhận diện:

- **Đám mây ngẫu nhiên quanh 0:** phù hợp với mô hình không còn cấu trúc sai số rõ trong biểu đồ này.
- **Dạng cong:** có thể mô hình bỏ sót quan hệ phi tuyến.
- **Hình phễu:** phương sai sai số có thể thay đổi theo mức dự đoán.
- **Cụm nhóm:** có thể thiếu đặc trưng hoặc nhóm có cơ chế sinh dữ liệu khác.
- **Một số điểm rất xa:** cần kiểm tra ngoại lệ, leverage hoặc lỗi đo.

Biểu đồ không chứng minh một giả định thống kê đúng; nó giúp đặt giả thuyết cần kiểm tra.

### 8.2. Residual theo từng đặc trưng

Vẽ phần dư theo từng đặc trưng có thể phát hiện mô hình bỏ sót quan hệ. Nếu phần dư tăng dần theo `study_minutes`, có thể dạng hàm chưa đủ linh hoạt hoặc một biến quan trọng đang thiếu.

### 8.3. Phân tích sai số theo nhóm

Không chỉ tính MAE toàn bộ. Hãy so sánh MAE/RMSE theo:

- Loại khóa học hoặc cấp độ.
- Nhóm học viên có cỡ mẫu khác nhau.
- Thiết bị, khu vực hoặc thời gian.
- Vùng nhãn thấp, trung bình, cao.

Một mô hình có MAE tổng thể thấp vẫn có thể sai số lớn ở nhóm ít dữ liệu. Luôn hiển thị số lượng mẫu của từng nhóm để tránh diễn giải tỷ lệ trên mẫu rất nhỏ.

## 9. Khi nào mô hình phi tuyến thực sự tốt hơn?

Một mô hình phi tuyến có thể đáng chọn nếu:

- CV và test cho thấy cải thiện ổn định trên metric quan trọng.
- Residual của mô hình tuyến tính có cấu trúc cong hoặc tương tác mà mô hình mới xử lý tốt hơn.
- Cải thiện xuất hiện ở những nhóm quan trọng, không chỉ một vài điểm ngoại lệ.
- Lợi ích dự đoán đủ bù chi phí huấn luyện, suy luận, giám sát và giải thích.

Mô hình phi tuyến chưa chắc tốt hơn nếu:

- Điểm train tăng mạnh nhưng CV/test không tăng: dấu hiệu overfitting.
- Chênh lệch score nhỏ và không ổn định giữa folds.
- Mô hình dựa vào feature leakage hoặc đặc trưng chỉ có sau thời điểm dự đoán.
- Tăng chi phí đáng kể mà không cải thiện quyết định nghiệp vụ.
- Kết quả rất nhạy với seed hoặc một vài quan sát.

### 9.1. Bảng so sánh minh họa

Bảng sau là **số liệu giả lập** để minh họa cách diễn giải, không phải kết quả của bộ dữ liệu thực:

| Mô hình | CV MAE (điểm) | CV RMSE (điểm) | CV \(R^2\) | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| Baseline trung bình | 12,0 | 15,0 | 0,00 | Mốc đơn giản |
| Linear Regression | 8,1 | 10,6 | 0,50 | Cải thiện rõ, dễ diễn giải |
| Random Forest | 7,5 | 9,9 | 0,56 | Tốt hơn một chút, phức tạp hơn |
| Gradient Boosting | 7,3 | 9,8 | 0,57 | Điểm trung bình tốt nhất trong bảng |

Trong ví dụ, Gradient Boosting có CV MAE thấp nhất, nhưng chỉ hơn Random Forest 0,2 điểm MAE và hơn Linear Regression 0,8 điểm. Cần xem độ lệch giữa các folds, test độc lập, độ ổn định theo nhóm và chi phí vận hành trước khi quyết định. Không thể kết luận cải thiện có ý nghĩa chỉ từ bảng trung bình.

## 10. Khả năng diễn giải, ngoại suy và chi phí vận hành

| Tiêu chí | Linear Regression | Mô hình phi tuyến thường gặp |
| --- | --- | --- |
| **Diễn giải** | Hệ số dễ trình bày nếu đặc trưng và tương quan được hiểu đúng | Thường khó diễn giải trực tiếp hơn; cần công cụ bổ sung |
| **Quan hệ cong/tương tác** | Cần biến đổi hoặc tạo tương tác | Có thể học tự động ở mức độ khác nhau |
| **Huấn luyện** | Thường nhanh | Có thể tốn thời gian và cần điều chỉnh siêu tham số |
| **Suy luận** | Thường rất nhanh | Cây ensemble có thể nặng hơn |
| **Ngoại suy** | Có thể tiếp tục theo xu hướng tuyến tính, nhưng dễ tạo giá trị vô lý | Cây thường dự đoán trong phạm vi giá trị lá đã học, ngoại suy kém |
| **Độ ổn định** | Có thể nhạy với đa cộng tuyến và ngoại lệ | Có thể nhạy với dữ liệu, seed và siêu tham số |
| **Yêu cầu scale** | Có ích cho regularization và diễn giải hệ số | Phụ thuộc mô hình; cây thường ít cần scale, kNN/SVR thường cần |

**Ngoại suy (extrapolation)** là dự đoán ngoài miền giá trị đã thấy. Ví dụ, nếu train chỉ có học viên học từ 0 đến 120 phút mỗi ngày, dự đoán cho 600 phút/ngày là ngoại suy. Linear Regression có thể tiếp tục đường thẳng; mô hình cây có thể trả giá trị gần trung bình của vùng lá cuối. Không cách nào tự bảo đảm kết quả đúng ngoài miền dữ liệu.

Khi triển khai, cần xem chi phí lấy đặc trưng. Nếu mô hình phi tuyến cần dữ liệu khó thu thập hoặc chỉ có sau thời điểm dự đoán, điểm CV cao hơn cũng không làm nó khả thi.

## 11. Thực hành Python: so sánh baseline, tuyến tính và phi tuyến

Ví dụ dùng bộ dữ liệu Diabetes có sẵn trong scikit-learn để minh họa bài toán hồi quy. Đây là **dữ liệu học tập công khai**, không phải hướng dẫn xây dựng hệ thống chẩn đoán hay quyết định y tế.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install scikit-learn pandas numpy matplotlib
```

### 11.1. Tải dữ liệu và chia tập

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.datasets import load_diabetes
from sklearn.model_selection import train_test_split, KFold, cross_validate
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

dataset = load_diabetes(as_frame=True)
X = dataset.data
y = dataset.target

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
)

cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
```

Tập test được giữ riêng. Không dùng nó để chọn đặc trưng, điều chỉnh siêu tham số hoặc chọn mô hình.

### 11.2. Khai báo các mô hình ứng viên

```python
models = {
    "baseline_mean": DummyRegressor(strategy="mean"),
    "baseline_median": DummyRegressor(strategy="median"),
    "linear_ols": make_pipeline(
        StandardScaler(),
        LinearRegression(),
    ),
    "ridge": make_pipeline(
        StandardScaler(),
        Ridge(alpha=1.0),
    ),
    "random_forest": RandomForestRegressor(
        n_estimators=300,
        min_samples_leaf=3,
        random_state=42,
        n_jobs=1,
    ),
    "hist_gradient_boosting": HistGradientBoostingRegressor(
        max_iter=150,
        learning_rate=0.05,
        max_leaf_nodes=15,
        l2_regularization=1.0,
        random_state=42,
    ),
}
```

Hai baseline dùng trung bình và trung vị. OLS và Ridge được đặt trong pipeline có StandardScaler; Random Forest và HistGradientBoosting thường không cần chuẩn hóa đặc trưng để chia nhánh. Tất cả mô hình được đánh giá bằng cùng folds.

### 11.3. Đánh giá bằng cross-validation trên train

```python
scoring = {
    "mae": "neg_mean_absolute_error",
    "mse": "neg_mean_squared_error",
    "r2": "r2",
}

rows = []
for name, model in models.items():
    scores = cross_validate(
        model,
        X_train,
        y_train,
        cv=cv,
        scoring=scoring,
        return_train_score=True,
        n_jobs=-1,
    )

    rows.append({
        "model": name,
        "cv_mae": -scores["test_mae"].mean(),
        "cv_rmse": np.sqrt(-scores["test_mse"].mean()),
        "cv_r2": scores["test_r2"].mean(),
        "train_mae": -scores["train_mae"].mean(),
    })

cv_table = pd.DataFrame(rows).sort_values("cv_mae")
print(cv_table.to_string(index=False))
```

Scikit-learn dùng dấu âm cho scoring loss vì quy ước điểm càng lớn càng tốt. Vì vậy phải đổi dấu neg_mean_absolute_error và neg_mean_squared_error trước khi diễn giải. RMSE trong bảng được tính bằng căn bậc hai của **MSE trung bình qua folds**.

### 11.4. Chọn mô hình bằng CV và đánh giá test một lần

Trong ví dụ này, tiêu chí chính được chọn trước là **CV MAE thấp nhất**. Sau khi chọn, fit mô hình trên toàn bộ train và đánh giá trên test:

```python
best_name = cv_table.iloc[0]["model"]
best_model = models[best_name]
best_model.fit(X_train, y_train)

test_pred = best_model.predict(X_test)
test_mae = mean_absolute_error(y_test, test_pred)
test_rmse = np.sqrt(mean_squared_error(y_test, test_pred))
test_r2 = r2_score(y_test, test_pred)

print("Selected by CV:", best_name)
print("Test MAE:", round(test_mae, 3))
print("Test RMSE:", round(test_rmse, 3))
print("Test R2:", round(test_r2, 3))
```

Test chỉ được dùng ở bước cuối. Nếu sau khi xem test lại thay đổi mô hình hoặc siêu tham số, test đã trở thành một phần của quá trình lựa chọn và cần một tập đánh giá mới hoặc nested CV.

### 11.5. Xem phần dư của mô hình được chọn

```python
residuals = y_test - test_pred

fig, axes = plt.subplots(1, 2, figsize=(11, 4))

axes[0].scatter(test_pred, residuals, alpha=0.7)
axes[0].axhline(0, linestyle="--")
axes[0].set_xlabel("Predicted value")
axes[0].set_ylabel("Residual")
axes[0].set_title("Residual vs predicted")

axes[1].hist(residuals, bins="auto", edgecolor="black")
axes[1].set_xlabel("Residual")
axes[1].set_ylabel("Count")
axes[1].set_title("Residual distribution")

plt.tight_layout()
plt.show()
```

Biểu đồ phần dư giúp tìm dấu hiệu sai số có cấu trúc. Nếu thấy dạng cong, hình phễu hoặc các cụm, hãy kiểm tra lại đặc trưng, phân nhóm, cách chia dữ liệu và dạng mô hình. Không nên kết luận mô hình tốt chỉ vì histogram phần dư gần đối xứng.

## 12. Diễn giải kết quả so sánh

Khi đọc bảng CV và test, hãy trả lời theo thứ tự:

1. **Baseline có mạnh không?** Nếu baseline gần bằng mô hình, mô hình chưa tạo ra cải thiện đủ rõ.
2. **Linear Regression có cải thiện ổn định không?** Nếu có, quan hệ tuyến tính có thể đã nắm bắt được phần lớn tín hiệu.
3. **Mô hình phi tuyến cải thiện ở đâu?** Xem MAE/RMSE, residual, nhóm và vùng nhãn.
4. **Chênh lệch có ổn định không?** So sánh độ phân tán giữa folds, không chỉ mean.
5. **Chi phí có xứng đáng không?** Cân nhắc độ trễ, khả năng giải thích, dữ liệu đầu vào và bảo trì.
6. **Test có độc lập không?** Đảm bảo không điều chỉnh mô hình dựa trên kết quả test.

### 12.1. Train score tốt nhưng validation kém

Đây thường là dấu hiệu **overfitting**: mô hình ghi nhớ nhiễu hoặc cấu trúc riêng của train. Các biện pháp có thể gồm:

- Giảm độ sâu/số lá của cây.
- Tăng regularization.
- Giảm số đặc trưng nhiễu.
- Thu thập thêm dữ liệu đại diện.
- Dùng CV phù hợp với nhóm và thời gian.
- Giảm số lần thử siêu tham số hoặc dùng nested CV để đánh giá quy trình chọn.

### 12.2. Train và validation đều kém

Đây có thể là **underfitting**, đặc trưng chưa đủ thông tin, nhãn nhiều nhiễu, hoặc mô hình không phù hợp với cấu trúc dữ liệu. Cần kiểm tra chất lượng dữ liệu, cách định nghĩa mục tiêu, đặc trưng và dạng mô hình.

### 12.3. CV tốt nhưng test kém

Có thể do:

- Test thuộc giai đoạn hoặc nhóm khác với train.
- Phân phối dữ liệu thay đổi (data drift).
- Test nhỏ và biến động ngẫu nhiên lớn.
- Có leakage trong CV hoặc cách chia chưa phản ánh triển khai.
- Quy trình tiền xử lý lúc fit và inference khác nhau.

Không nên liên tục điều chỉnh mô hình để “đuổi theo” một test đã xem nhiều lần. Hãy xác định nguyên nhân và dùng một đánh giá độc lập mới nếu cần.

## 13. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không có baseline | Không biết mô hình có tạo giá trị không | Thử mean/median hoặc baseline nghiệp vụ |
| Tính baseline từ toàn bộ nhãn trước khi chia | Leakage từ test | Fit baseline riêng trong từng fold/train |
| Chỉ so sánh điểm train | Đánh giá quá lạc quan | Dùng CV và test độc lập |
| Dùng metric không phù hợp | Tối ưu sai loại lỗi | Chọn MAE/RMSE/metric theo chi phí |
| Fit scaler trên toàn bộ dữ liệu trước CV | Validation lọt vào preprocessing | Đặt scaler trong Pipeline |
| Chọn mô hình bằng test nhiều lần | Test trở thành validation | Chọn bằng CV/validation, test một lần |
| Cho rằng R² âm là lỗi tính toán | Bỏ qua mô hình kém hơn baseline | Diễn giải R² theo mốc trung bình của tập đánh giá |
| Thấy mô hình phi tuyến tốt hơn trên train rồi kết luận | Overfitting | Xem CV, test và residual |
| Coi hệ số là quan hệ nhân quả | Suy luận sai | Phân biệt mô tả dự đoán với thiết kế nhân quả |
| Ngoại suy ngoài miền dữ liệu | Dự đoán thiếu tin cậy | Theo dõi phạm vi đầu vào và cảnh báo ngoài miền |
| Chia ngẫu nhiên dữ liệu theo dòng có nhóm | Rò rỉ giữa train/test | Chia theo group hoặc thời gian đúng mục tiêu |
| Bỏ qua sai số theo nhóm | Một số nhóm chịu lỗi cao bị che khuất | Báo cáo metric và số lượng theo nhóm |

## 14. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — So sánh baseline và Linear Regression

Cho dữ liệu:

| \(x\) | \(y\) |
| ---: | ---: |
| 1 | 3 |
| 2 | 5 |
| 3 | 7 |
| 4 | 9 |

1. Tính baseline trung bình.
2. Tính MAE và RMSE của baseline.
3. Tìm đường hồi quy tuyến tính phù hợp.
4. Vì sao kết quả khớp hoàn hảo trên bảng nhỏ chưa chứng minh khả năng khái quát hóa?

### Bài tập 2 — Chọn metric

Một hệ thống dự đoán thời gian hoàn thành khóa học. Phần lớn sai số nằm trong khoảng 1–3 ngày, nhưng một số trường hợp dự đoán lệch 40 ngày.

1. MAE và RMSE phản ánh hai khía cạnh nào khác nhau?
2. Nếu sai số cực lớn gây hậu quả cao, nên chú ý metric nào?
3. Vì sao vẫn cần xem phân phối phần dư thay vì chỉ một metric?

### Bài tập 3 — Chọn mô hình

Linear Regression có CV MAE 8,0; Random Forest có CV MAE 7,7; độ lệch MAE giữa các folds của Random Forest lớn hơn rõ rệt. Random Forest cũng có độ trễ suy luận cao hơn.

Hãy nêu các thông tin cần xem trước khi chọn mô hình: test, độ phân tán folds, sai số theo nhóm, chi phí vận hành và mức cải thiện nghiệp vụ.

### Bài tập 4 — Chẩn đoán phần dư

Residual vs fitted plot của Linear Regression tạo thành một đường cong rõ rệt. Hãy nêu hai giả thuyết có thể giải thích hình dạng đó và đề xuất cách kiểm tra một mô hình phi tuyến có cải thiện hay không.

### Bài tập 5 — Chia dữ liệu đúng

Một học viên có nhiều dòng hoạt động theo tuần. Mục tiêu là dự đoán điểm cuối khóa của **học viên mới** ở cohort sắp tới. Hãy chọn group key và cách chia thời gian phù hợp; chỉ ra một đặc trưng có nguy cơ leakage nếu nó được ghi sau khi khóa kết thúc.

### Gợi ý tự đối chiếu

**Bài 1:** Baseline trung bình là 6; sai số tuyệt đối 3, 1, 1, 3 nên MAE = 2. Sai số bình phương 9, 1, 1, 9 nên MSE = 5 và RMSE = căn bậc hai của 5, xấp xỉ 2,236. Đường OLS là \(\hat y=1+2x\), khớp đúng bốn điểm. Bảng nhỏ được tạo theo một đường thẳng nên không đại diện cho nhiễu, thay đổi nhóm hoặc dữ liệu mới.

**Bài 2:** MAE đo sai số tuyệt đối trung bình; RMSE phạt lỗi lớn mạnh hơn. Khi lỗi 40 ngày có chi phí cao, cần xem RMSE cùng các lỗi cực đoan. Phần dư cho biết lỗi tập trung ở vùng nào, có lệch hệ thống hoặc nhóm chịu sai số lớn không.

**Bài 3:** Cần xem chênh lệch CV so với độ biến động giữa folds, test độc lập, MAE/RMSE và residual theo nhóm, độ ổn định qua seed/thời gian, độ trễ và chi phí vận hành. Nếu cải thiện nhỏ, không ổn định và chi phí cao, Linear Regression có thể là lựa chọn hợp lý hơn; quyết định phải theo yêu cầu nghiệp vụ.

**Bài 4:** Đường cong có thể cho thấy quan hệ giữa đặc trưng và nhãn phi tuyến, hoặc thiếu một biến/tương tác khiến phần dư có cấu trúc. Có thể thử biến đổi polynomial/spline hoặc một mô hình cây, so sánh bằng cùng CV và test độc lập; kiểm tra residual và nhóm để xác nhận cải thiện.

**Bài 5:** Nếu cần học viên mới, giữ toàn bộ bản ghi của một student_id cùng partition; nếu cohort sắp tới là tương lai, train trên cohort/thời gian trước và test trên giai đoạn sau. final_score hoặc bất kỳ kết quả chỉ có sau khi kết thúc khóa đều không được dùng làm đặc trưng tại thời điểm dự đoán.

## 15. Ghi nhớ

Khi so sánh hồi quy tuyến tính với baseline và mô hình phi tuyến, hãy nhớ:

1. **Baseline là mốc bắt buộc:** mô hình phải tạo giá trị tốt hơn một quy tắc đơn giản phù hợp.
2. **Linear Regression là mốc có cấu trúc:** dễ diễn giải, nhanh và có thể rất hiệu quả khi quan hệ gần tuyến tính hoặc đặc trưng được thiết kế phù hợp.
3. **Mô hình phi tuyến là ứng viên, không phải mặc định:** chỉ chọn khi cải thiện dự đoán ổn định và xứng đáng với chi phí.
4. **Metric phải gắn với chi phí sai:** MAE, RMSE và \(R^2\) trả lời các câu hỏi khác nhau.
5. **Đánh giá phải công bằng:** cùng folds, pipeline preprocessing, group/time split và test độc lập.
6. **Phần dư cho biết mô hình còn bỏ sót điều gì:** xem dạng cong, phương sai thay đổi, ngoại lệ và sai số theo nhóm.
7. **Khái quát hóa quan trọng hơn độ khớp train:** dữ liệu mới, thay đổi theo thời gian và phạm vi đầu vào quyết định mô hình có dùng được hay không.

Một mô hình tốt không chỉ có điểm số cao. Nó cần vượt baseline một cách ổn định, phù hợp với dữ liệu có sẵn tại thời điểm dự đoán, có sai số chấp nhận được và đáp ứng giới hạn giải thích, chi phí cùng vận hành của bài toán thực tế.
