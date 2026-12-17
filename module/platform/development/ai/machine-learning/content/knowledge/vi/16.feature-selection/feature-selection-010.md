# So sánh mô hình trước và sau chọn đặc trưng theo cùng quy trình

Một bộ dữ liệu có 500 cột không có nghĩa mô hình cần dùng cả 500 cột. Một số cột chứa tín hiệu hữu ích, một số chỉ lặp lại thông tin, một số nhiễu hoặc khó thu thập, và một số có thể làm lộ nhãn. **Chọn đặc trưng** (*feature selection*) tìm một tập con phù hợp hơn cho mục tiêu dự đoán. Nhưng nếu mô hình trước chọn đặc trưng được đánh giá trên một cách chia dữ liệu, còn mô hình sau chọn đặc trưng được đánh giá trên cách chia khác, ta không thể biết chênh lệch đến từ đặc trưng hay từ dữ liệu đánh giá.

Bài học thuộc chương **Chọn đặc trưng** của module **AI_MACHINE_LEARNING**. Trọng tâm là thiết kế một phép so sánh công bằng giữa mô hình dùng toàn bộ đặc trưng đầu vào và mô hình dùng tập đặc trưng đã chọn: cùng đơn vị quan sát, cùng nhãn, cùng cách chia train/validation/test, cùng họ mô hình, cùng thước đo và cùng ngân sách đánh giá. Việc chọn đặc trưng phải nằm bên trong pipeline huấn luyện để tránh rò rỉ; sau đó cần xem cả chất lượng dự đoán, độ ổn định của tập được chọn và chi phí tính toán/vận hành.

Các con số và dữ liệu trong ví dụ dưới đây là **dữ liệu giả lập để học**, không đại diện cho dữ liệu của doanh nghiệp hoặc khách hàng thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích và giới hạn của chọn đặc trưng, phân biệt chọn đặc trưng với trích xuất/giảm chiều.
2. Thiết kế baseline dùng toàn bộ đặc trưng và mô hình sau chọn đặc trưng trên cùng một quy trình thực nghiệm.
3. Đặt bước chọn đặc trưng bên trong pipeline và từng fold để tránh leakage.
4. Chọn cách chia dữ liệu phù hợp với phân loại, nhóm thực thể hoặc chuỗi thời gian.
5. So sánh mô hình bằng metric phù hợp, chênh lệch ghép cặp qua fold, phân tích sai số và độ ổn định.
6. Đánh giá chi phí fit, inference, bộ nhớ, tạo đặc trưng và duy trì dữ liệu.
7. Quyết định giữ tập con đặc trưng khi lợi ích dự đoán hoặc vận hành được xác nhận trên dữ liệu chưa thấy.

## 1. Chọn đặc trưng giải quyết vấn đề gì?

### 1.1. Tập đặc trưng đầu vào và tập con được chọn

Giả sử dữ liệu ban đầu có \(p\) đặc trưng:

\[
X=(X_1,X_2,\ldots,X_p).
\]

Chọn đặc trưng tìm một tập chỉ số \(S\subseteq\{1,\ldots,p\}\), rồi xây mô hình bằng:

\[
X_S=\{X_j:j\in S\}.
\]

Mục tiêu không đơn giản là làm số cột nhỏ nhất. Ta muốn giữ thông tin cần thiết cho nhiệm vụ dự đoán, đồng thời giảm nhiễu, dư thừa, chi phí thu thập/tính toán và độ phức tạp triển khai. Một tập con tốt phụ thuộc vào **dữ liệu, nhãn, họ mô hình, metric, cách chia dữ liệu và mục tiêu vận hành**.

Ví dụ phát hiện giao dịch gian lận:

- `amount`, `transaction_hour`, `account_age_days` có thể mang tín hiệu.
- Hai cột cùng biểu diễn số tiền theo đơn vị khác nhau có thể dư thừa.
- Một mã nội bộ ngẫu nhiên có thể không mang thông tin khái quát.
- `investigation_result` chỉ có sau khi điều tra xong có thể rò rỉ nhãn nếu nhiệm vụ là dự đoán trước điều tra.
- Một đặc trưng lịch sử có ích nhưng cần truy vấn rất nhiều dữ liệu có thể quá đắt để tính trực tuyến.

### 1.2. Chọn đặc trưng khác trích xuất đặc trưng

| Cách tiếp cận | Điều xảy ra với đầu vào | Ví dụ |
| --- | --- | --- |
| **Feature selection** | Giữ một số cột gốc, bỏ cột khác. | Giữ `amount`, `account_age_days`, bỏ `internal_note_id`. |
| **Feature extraction** | Tạo biểu diễn mới từ nhiều cột. | PCA tạo thành phần chính là tổ hợp tuyến tính của các biến. |
| **Feature engineering** | Tạo hoặc biến đổi cột dựa trên kiến thức miền. | Tỷ lệ tiền hiện tại so với trung bình 30 ngày. |

PCA có thể giảm số chiều nhưng thành phần chính không còn là các cột gốc. Feature selection giữ khả năng truy nguyên cột được chọn, dù điều đó không tự bảo đảm quan hệ nhân quả hoặc giải thích hoàn chỉnh.

### 1.3. Khi nào nên thử chọn đặc trưng?

- Số chiều lớn so với số mẫu, nguy cơ overfit cao.
- Có nhiều cột tương quan hoặc gần trùng thông tin.
- Thu thập, tính toán hoặc lưu trữ một số đặc trưng tốn kém.
- Mô hình khó diễn giải hoặc khó duy trì do đầu vào quá rộng.
- Muốn kiểm tra một giả thuyết: một nhóm đặc trưng có thật sự đóng góp vào dự đoán không?

Không phải lúc nào chọn đặc trưng cũng cải thiện metric. Mô hình regularized như Logistic Regression với L1, Random Forest hoặc Gradient Boosting có thể tự giảm ảnh hưởng của một số cột; chọn thêm một bước có thể không đem lại lợi ích đáng kể, thậm chí làm mất tín hiệu yếu nhưng hữu ích khi kết hợp.

## 2. Thiết kế phép so sánh công bằng

### 2.1. Hai nhánh cần so sánh

Ta định nghĩa:

- **Baseline / Before:** dùng toàn bộ đặc trưng hợp lệ đã xác định trước.
- **Selected / After:** dùng cùng dữ liệu nhưng chỉ giữ tập con được chọn bởi phương pháp đã công bố.

Để chênh lệch có ý nghĩa, hai nhánh phải dùng:

1. Cùng tập quan sát, cùng định nghĩa nhãn và cùng thời điểm sẵn có của đặc trưng.
2. Cùng cách chia train/validation/test hoặc cùng danh sách fold.
3. Cùng họ mô hình và cùng quy trình tiền xử lý, trừ bước chọn đặc trưng là biến can thiệp đang được kiểm tra.
4. Cùng metric, ngưỡng quyết định hoặc quy tắc chọn ngưỡng.
5. Cùng ngân sách tuning hoặc quy tắc tuning được công bố.
6. Cùng môi trường benchmark và điều kiện đo chi phí.

Nếu đồng thời đổi mô hình từ Logistic Regression sang Random Forest, đổi cách chia dữ liệu và chọn đặc trưng, ta không còn biết yếu tố nào tạo ra khác biệt. Có thể thực hiện thí nghiệm mở rộng nhiều yếu tố, nhưng cần tách rõ từng câu hỏi.

### 2.2. Một bảng thiết kế thí nghiệm

| Thành phần | Before | After |
| --- | --- | --- |
| Quan sát và nhãn | Cùng train/validation/test | Cùng train/validation/test |
| Đầu vào | Tất cả cột hợp lệ | Tập con được chọn từ train |
| Tiền xử lý | Fit trong train/fold | Fit trong train/fold |
| Bộ ước lượng | Ví dụ Logistic Regression | Cùng Logistic Regression |
| Hyperparameter | Cố định hoặc tune theo quy tắc | Cùng không gian/chiến lược tune hợp lý |
| Đánh giá | Cùng fold và metric | Cùng fold và metric |
| Chi phí | Fit, score, inference, RAM | Đo cùng cách |

**Điều kiện quan trọng:** tập đặc trưng được chọn phải được học từ phần train tương ứng. Nếu dùng nhãn toàn bộ dữ liệu để xếp hạng đặc trưng trước khi chia fold, kết quả CV sẽ bị lạc quan.

### 2.3. Chọn cách chia dữ liệu theo mục tiêu triển khai

| Cấu trúc dữ liệu | Cách chia thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| Mỗi dòng độc lập, cùng phân phối | Train/test stratified; Stratified K-fold cho phân loại. | Fold làm mất lớp hiếm hoặc tỷ lệ lớp thay đổi quá lớn. |
| Nhiều dòng trên cùng khách hàng/thiết bị | Group split hoặc GroupKFold nếu mục tiêu là thực thể mới. | Cùng thực thể xuất hiện ở train và validation khi cần đánh giá trên thực thể chưa thấy. |
| Dữ liệu theo thời gian | Chia theo thời gian, TimeSeriesSplit hoặc backtest theo kỳ. | Dùng tương lai để chọn đặc trưng cho quá khứ. |
| Nhãn có cửa sổ dự báo và đến muộn | Chia theo thời điểm nhãn trưởng thành; cân nhắc gap/embargo. | Dùng nhãn chưa hoàn tất hoặc cửa sổ nhãn chồng lấn sai cách. |

Nếu mục tiêu triển khai là dự đoán giao dịch mới của merchant đã biết, chia theo merchant có thể đánh giá quá khó so với vận hành; nếu mục tiêu là merchant hoàn toàn mới, random split từng giao dịch lại quá lạc quan. Phải chọn cách chia theo **câu hỏi tổng quát hóa cần trả lời**, không chọn chỉ vì tiện.

## 3. Vì sao feature selection phải nằm bên trong pipeline?

### 3.1. Leakage khi chọn đặc trưng trước cross-validation

Giả sử có 1.000 dòng và 100 đặc trưng. Ta tính tương quan từng cột với nhãn trên toàn bộ 1.000 dòng, chọn 10 cột cao nhất, rồi mới chia 5 fold. Nhãn của mỗi fold validation đã được dùng để chọn 10 cột. Khi đánh giá fold đó, thông tin nhãn validation đã ảnh hưởng tới tập đặc trưng của mô hình.

Vấn đề này vẫn xảy ra dù mô hình được fit riêng trên phần train của từng fold. Rò rỉ nằm ở **bước lựa chọn đặc trưng trước khi chia fold**, không chỉ ở bước fit mô hình.

### 3.2. Pipeline bảo vệ ranh giới fit/transform

Đặt tiền xử lý, chọn đặc trưng và mô hình trong một `Pipeline`:

```text
Outer train của một fold
        |
        v
  Fit imputer/scaler
        |
        v
  Fit feature selector
        |
        v
  Fit estimator
        |
        v
  Dự đoán outer validation
        |
        v
  Tính metric
```

Khi cross-validation gọi `fit` cho từng fold, pipeline chỉ học ngưỡng, thứ hạng, trung bình, hệ số hoặc tập cột từ phần train của fold đó. Validation chỉ đi qua `transform` và `predict`.

### 3.3. Nested cross-validation khi phải chọn số lượng đặc trưng

Nếu \(k\) trong `SelectKBest(k=...)` được chọn bằng dữ liệu, \(k\) là một hyperparameter. Chọn \(k\) bằng CV rồi báo chính điểm CV tốt nhất có thể lạc quan vì đã chọn kết quả tốt nhất trong nhiều thử nghiệm.

Nested CV dùng:

- **Inner CV:** chọn \(k\), loại selector, regularization và các hyperparameter khác trên outer train.
- **Outer CV:** đánh giá pipeline đã được inner CV lựa chọn trên outer validation chưa tham gia quyết định đó.

Khi có test độc lập, vẫn giữ test đến cuối. Sau khi ước lượng hiệu năng bằng nested CV và khóa quy trình, có thể tìm cấu hình cuối trên toàn bộ development data, fit lại và đánh giá test một lần.

Nếu số mẫu nhỏ, nested CV có thể tốn thời gian. Có thể dùng một validation được tách trước, nhưng phải giữ nó đúng vai trò và không dùng test để tuning.

## 4. Các nhóm phương pháp chọn đặc trưng

### 4.1. Filter methods

Filter chấm điểm từng đặc trưng hoặc cặp đặc trưng dựa trên thống kê, thường trước khi huấn luyện mô hình cuối:

| Phương pháp | Ý tưởng | Ưu điểm và giới hạn |
| --- | --- | --- |
| Variance Threshold | Bỏ cột gần như không thay đổi. | Nhanh, không dùng nhãn; phương sai thấp không đồng nghĩa vô ích trong mọi bài toán. |
| Pearson/Spearman | Đo liên hệ đơn biến. | Dễ hiểu; có thể bỏ sót phi tuyến, tương tác và quan hệ theo nhóm. |
| ANOVA F-test | So sánh biến thiên giữa lớp với biến thiên trong lớp. | Dùng cho đặc trưng số và nhãn phân loại; nhạy với giả định và chỉ nhìn quan hệ đơn biến. |
| Chi-square | Đo liên hệ giữa đặc trưng không âm và nhãn phân loại. | Thường dùng với tần suất/one-hot không âm; cần xử lý đúng miền giá trị. |
| Mutual Information | Đo phụ thuộc thống kê tổng quát hơn tuyến tính. | Có thể phát hiện phi tuyến; ước lượng từ mẫu có nhiễu và tốn tính toán hơn tương quan đơn giản. |

Filter thường nhanh, nhưng chọn từng cột riêng lẻ có thể bỏ qua tương tác. Hai biến yếu khi xét riêng vẫn có thể hữu ích khi kết hợp.

### 4.2. Wrapper methods

Wrapper đánh giá các tập đặc trưng bằng cách huấn luyện mô hình:

- **Forward selection:** bắt đầu từ tập rỗng, lần lượt thêm cột tạo cải thiện tốt nhất.
- **Backward elimination:** bắt đầu từ tập đầy đủ, lần lượt bỏ cột ít cần thiết.
- **Recursive Feature Elimination (RFE):** fit mô hình, xếp hạng độ quan trọng, bỏ dần đặc trưng.
- **Sequential Feature Selection:** tìm tập con theo tiêu chí và chiến lược đã định.

Wrapper có thể phản ánh tương tác với mô hình cụ thể, nhưng tốn nhiều lần fit và có thể overfit vào validation nếu không có outer evaluation. Với \(p\) lớn, số tập con khả dĩ là \(2^p\), nên tìm kiếm toàn diện thường không thực tế.

### 4.3. Embedded methods

Embedded selection xảy ra trong quá trình học mô hình:

- Logistic Regression với L1 có thể đẩy một số hệ số về 0.
- Elastic Net kết hợp L1/L2, hữu ích khi có các biến tương quan.
- Một số mô hình cây cung cấp độ quan trọng để xếp hạng đặc trưng.

Độ quan trọng của cây dựa trên impurity có thể thiên lệch về biến nhiều mức hoặc liên tục; permutation importance đo suy giảm metric khi xáo trộn một cột nhưng có thể chia sẻ tín hiệu giữa các biến tương quan. Không nên coi bất kỳ điểm importance nào là đóng góp nhân quả.

### 4.4. Chọn ở cấp cột hay cấp nhóm?

Với biến phân loại, one-hot encoding có thể biến một biến gốc thành nhiều cột. Chọn một vài dummy riêng lẻ có thể tạo biểu diễn khó giải thích (ví dụ giữ `region_North` nhưng bỏ các vùng khác). Nếu câu hỏi là giữ/bỏ **biến gốc**, nên chọn theo nhóm hoặc dùng phương pháp group-aware. Cũng cần phân biệt:

- Chọn cột sau khi one-hot: giữ một số mức cụ thể.
- Chọn biến gốc trước mã hóa: giữ hoặc bỏ toàn bộ biến.
- Chọn nhóm đặc trưng cùng nguồn/ý nghĩa: đánh giá chi phí và tín hiệu theo nhóm.

## 5. Metric để so sánh trước và sau

### 5.1. Phân loại

Chọn metric theo hậu quả của sai lầm và tỷ lệ lớp:

| Metric | Diễn giải | Khi cần chú ý |
| --- | --- | --- |
| Accuracy | Tỷ lệ dự đoán đúng tại một ngưỡng. | Có thể đánh lừa khi lớp mất cân bằng. |
| Balanced accuracy | Trung bình recall của từng lớp. | Hữu ích khi muốn cân bằng đóng góp lớp. |
| Precision | Trong dự đoán dương, tỷ lệ dương thật. | Quan trọng khi cảnh báo giả tốn kém. |
| Recall | Trong mẫu dương thật, tỷ lệ được phát hiện. | Quan trọng khi bỏ sót có hậu quả lớn. |
| F1 | Trung bình điều hòa precision và recall. | Không phản ánh trực tiếp true negative hoặc chi phí cụ thể. |
| ROC-AUC | Khả năng xếp hạng dương cao hơn âm qua các ngưỡng. | Có thể lạc quan khi lớp dương rất hiếm. |
| Average Precision / PR-AUC | Chất lượng xếp hạng lớp dương. | Phụ thuộc prevalence và quy ước tính đường PR. |
| Log loss/Brier | Chất lượng xác suất dự đoán. | Cần đánh giá calibration và phân phối dữ liệu. |

Nếu chọn đặc trưng làm recall tăng nhưng precision giảm mạnh, quyết định có phù hợp không phụ thuộc khả năng xử lý cảnh báo và chi phí bỏ sót. Không có metric nào tự xác định quyết định kinh doanh.

### 5.2. Hồi quy

| Metric | Diễn giải | Lưu ý |
| --- | --- | --- |
| MAE | Sai số tuyệt đối trung bình. | Cùng đơn vị mục tiêu, ít nhạy với ngoại lệ lớn hơn RMSE. |
| RMSE | Căn bậc hai sai số bình phương trung bình. | Phạt mạnh sai số lớn. |
| \(R^2\) | Mức cải thiện so với baseline dự đoán trung bình theo định nghĩa chuẩn. | Có thể âm trên test; không phải phần trăm chính xác. |

Với mục tiêu lệch hoặc chi phí sai số bất đối xứng, cần metric phù hợp hơn thay vì chọn MAE/RMSE theo thói quen.

### 5.3. So sánh ghép cặp trên cùng fold

Nếu cùng một fold \(k\) có metric \(M_k^{all}\) và \(M_k^{selected}\), có thể tính:

\[
\Delta_k=M_k^{selected}-M_k^{all}.
\]

Với metric càng cao càng tốt, \(\Delta_k>0\) cho thấy nhánh selected tốt hơn trên fold đó. Báo trung bình và độ dao động của \(\Delta_k\), cùng kết quả từng fold hoặc theo thời gian. Đây là so sánh ghép cặp vì hai mô hình dùng cùng fold.

Không nên mặc định các fold độc lập hoàn toàn để áp dụng kiểm định thống kê đơn giản; các fold trong K-fold có phần dữ liệu train chồng lấn. Nếu cần suy luận thống kê chắc chắn hơn, cân nhắc repeated CV, bootstrap ở **đơn vị độc lập phù hợp** hoặc thiết kế kiểm định đã được xác định trước.

## 6. Đo chi phí bên cạnh metric

Chọn đặc trưng thường được kỳ vọng giảm chi phí, nhưng phải đo đúng phần chi phí bị tác động:

| Chỉ số | Điều cần đo |
| --- | --- |
| Số đặc trưng | \(p\) trước và \(|S|\) sau; tỷ lệ giảm. |
| Thời gian chọn | Thời gian fit selector và số lần mô hình phải fit trong tìm kiếm. |
| Thời gian huấn luyện | Fit toàn pipeline, cùng kích thước dữ liệu và môi trường. |
| Thời gian suy luận | Transform + predict; đo p50/p95/p99 hoặc batch latency. |
| Bộ nhớ | Ma trận đầu vào, RAM đỉnh của pipeline/model và bộ nhớ tạm. |
| Chi phí tạo dữ liệu | Truy vấn, join, tính tổng hợp, gọi dịch vụ và độ tươi của nguồn. |
| Chi phí vận hành | Số nguồn cần giám sát, lỗi pipeline, cập nhật schema và tái huấn luyện. |

**Giảm số cột không nhất thiết giảm chi phí tạo đặc trưng.** Nếu phải tính 500 cột tốn kém trước rồi mới loại 490 cột, inference vẫn phải trả phần lớn chi phí upstream. Muốn giảm chi phí thật, có thể cần loại nguồn/tính năng trước bước tính toán, tính trước (precompute), cache hoặc cập nhật gia tăng.

Benchmark phải cùng phần cứng, batch size, số luồng, phiên bản thư viện, warm-up và mức đồng thời. Một phép đo trung bình đơn lẻ không thể thay cho p95/p99 khi hệ thống có SLA.

## 7. Ví dụ tính tay: cùng fold, khác tập đặc trưng

Giả sử ta có 3 fold đánh giá và dùng Average Precision (AP), càng cao càng tốt:

| Fold | Mô hình all-features | Mô hình selected-features | \(\Delta_k\) |
| --- | ---: | ---: | ---: |
| 1 | 0,31 | 0,34 | +0,03 |
| 2 | 0,29 | 0,30 | +0,01 |
| 3 | 0,32 | 0,31 | -0,01 |

Trung bình:

\[
\overline M_{all}=\frac{0{,}31+0{,}29+0{,}32}{3}
=0{,}3067,
\]

\[
\overline M_{selected}=\frac{0{,}34+0{,}30+0{,}31}{3}
=0{,}3167.
\]

\[
\overline\Delta=\frac{0{,}03+0{,}01-0{,}01}{3}
=0{,}01.
\]

Trong ví dụ, selected tăng AP trung bình khoảng **0,01 điểm tuyệt đối**. Tuy nhiên fold 3 giảm; cần xem nguyên nhân, độ dao động, kích thước lớp dương và tính ổn định theo thời gian trước khi quyết định.

Giả sử số đặc trưng giảm từ 100 xuống 20 (giảm 80%), thời gian fit từ 120 ms xuống 85 ms, nhưng thời gian tạo đặc trưng vẫn 200 ms vì cả 100 cột đã được tính trước. Khi đó tổng thời gian chưa chắc giảm đáng kể. Phải đo cả pipeline end-to-end và xem có thể bỏ chi phí tạo các cột đã loại hay không.

## 8. Thực hành Python: so sánh mô hình trước và sau chọn đặc trưng

Ví dụ sử dụng Python, NumPy, pandas và scikit-learn. Cài thư viện trong môi trường học tập:

```bash
pip install numpy pandas scikit-learn
```

### 8.1. Tạo dữ liệu giả lập và tách test

Ta tạo 40 đặc trưng số, trong đó có 8 đặc trưng mang tín hiệu, 6 đặc trưng dư thừa/tương quan và phần còn lại là nhiễu. Nhãn phân loại mất cân bằng ở mức vừa phải.

```python
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    roc_auc_score, average_precision_score,
    balanced_accuracy_score, precision_score,
    recall_score, f1_score
)
from time import perf_counter

X_array, y_array = make_classification(
    n_samples=2400,
    n_features=40,
    n_informative=8,
    n_redundant=6,
    n_repeated=0,
    n_classes=2,
    weights=[0.85, 0.15],
    class_sep=0.9,
    flip_y=0.02,
    random_state=42,
)

feature_names = [f"feature_{i:02d}" for i in range(X_array.shape[1])]
X = pd.DataFrame(X_array, columns=feature_names)
y = pd.Series(y_array, name="target")

# Tách test trước mọi quyết định chọn đặc trưng.
X_dev, X_test, y_dev, y_test = train_test_split(
    X, y, test_size=0.20,
    stratify=y, random_state=42
)
print("Development:", X_dev.shape, "Test:", X_test.shape)
print("Positive rate:", round(y_dev.mean(), 3))
```

Ví dụ giả định mỗi dòng độc lập và cùng phân phối, nên dùng Stratified K-fold. Với dữ liệu khách hàng lặp, nhóm hoặc thời gian, cần thay cách chia như phần 2. Test được giữ riêng; không dùng test để chọn số cột hoặc phương pháp selector.

### 8.2. Tạo hai pipeline chỉ khác bước chọn đặc trưng

Ta dùng cùng Logistic Regression, cùng chuẩn hóa và cùng \(C=1\). Với nhánh selected, `SelectKBest(f_classif, k=14)` được đặt bên trong pipeline. \(k=14\) được cố định trước cho ví dụ; trong dự án, nếu chọn \(k\) từ dữ liệu thì phải dùng inner CV.

```python
def make_baseline():
    return Pipeline([
        ("scale", StandardScaler()),
        ("model", LogisticRegression(
            C=1.0, class_weight="balanced",
            max_iter=2000, random_state=42
        )),
    ])


def make_selected():
    return Pipeline([
        ("scale", StandardScaler()),
        ("select", SelectKBest(score_func=f_classif, k=14)),
        ("model", LogisticRegression(
            C=1.0, class_weight="balanced",
            max_iter=2000, random_state=42
        )),
    ])


baseline = make_baseline()
selected = make_selected()
```

Chuẩn hóa và selector đều được fit trong mỗi lần `Pipeline.fit`. Do đó khi cross-validation clone pipeline, các thống kê chuẩn hóa và điểm F chỉ được học từ fold train. `f_classif` phù hợp minh họa cho đặc trưng số và nhãn phân loại; không áp dụng nguyên xi cho mọi kiểu dữ liệu hoặc bài toán.

### 8.3. So sánh trên cùng các fold

```python
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=123)
same_splits = list(cv.split(X_dev, y_dev))

scoring = {
    "roc_auc": "roc_auc",
    "average_precision": "average_precision",
    "balanced_accuracy": "balanced_accuracy",
}

cv_all = cross_validate(
    baseline, X_dev, y_dev,
    cv=same_splits, scoring=scoring,
    return_train_score=False, n_jobs=1
)
cv_selected = cross_validate(
    selected, X_dev, y_dev,
    cv=same_splits, scoring=scoring,
    return_train_score=False, n_jobs=1
)


def summarize_cv(result):
    summary = {}
    for metric in scoring:
        values = result[f"test_{metric}"]
        summary[f"{metric}_mean"] = values.mean()
        summary[f"{metric}_std"] = values.std(ddof=1)
    summary["fit_time_mean_s"] = result["fit_time"].mean()
    summary["score_time_mean_s"] = result["score_time"].mean()
    return summary


comparison = pd.DataFrame({
    "all_features": summarize_cv(cv_all),
    "selected_features": summarize_cv(cv_selected),
}).T
print(comparison.round(4))

# Chênh lệch ghép cặp: mỗi phần tử dùng cùng một validation fold.
ap_delta_by_fold = (
    cv_selected["test_average_precision"]
    - cv_all["test_average_precision"]
)
print("AP delta by fold:", np.round(ap_delta_by_fold, 4))
print("Mean paired AP delta:", round(ap_delta_by_fold.mean(), 4))
```

Hai nhánh nhận **chính xác cùng danh sách fold**. Cột `fit_time` và `score_time` từ `cross_validate` cho biết thời gian fit/score trong môi trường hiện tại, nhưng vẫn chịu ảnh hưởng của tải máy, cache và hệ thống. Không được xem một chênh lệch nhỏ trong vài lần chạy là bằng chứng hiệu năng ổn định.

### 8.4. Fit trên toàn development và đánh giá test cuối

Sau khi quy trình được khóa, fit lại hai pipeline trên toàn bộ development data và đánh giá test:

```python
baseline_final = make_baseline().fit(X_dev, y_dev)
selected_final = make_selected().fit(X_dev, y_dev)


def test_metrics(model, X_eval, y_true):
    proba = model.predict_proba(X_eval)[:, 1]
    pred = (proba >= 0.5).astype(int)  # Ngưỡng định trước.
    return {
        "roc_auc": roc_auc_score(y_true, proba),
        "average_precision": average_precision_score(y_true, proba),
        "balanced_accuracy": balanced_accuracy_score(y_true, pred),
        "precision": precision_score(y_true, pred, zero_division=0),
        "recall": recall_score(y_true, pred, zero_division=0),
        "f1": f1_score(y_true, pred, zero_division=0),
    }


test_comparison = pd.DataFrame({
    "all_features": test_metrics(baseline_final, X_test, y_test),
    "selected_features": test_metrics(selected_final, X_test, y_test),
}).T
print("Final test results:")
print(test_comparison.round(4))

selected_names = X.columns[
    selected_final.named_steps["select"].get_support()
].tolist()
print("Selected feature names:", selected_names)
print("Selected count:", len(selected_names), "/", X.shape[1])
```

Hai nhánh trong ví dụ phải được xác định trước khi mở test; bảng kết quả là báo cáo cuối cho **phép so sánh đã định trước**. Quyết định chọn nhánh triển khai phải dựa trên CV/validation và tiêu chí nghiệp vụ đã khóa, không dựa vào việc chọn mô hình có điểm test cao hơn. Nếu nhìn test rồi đổi \(k\), phương pháp, danh sách cột hoặc chọn lại nhánh, test đã trở thành dữ liệu phát triển; cần một đánh giá cuối mới độc lập.

### 8.5. Đo thời gian suy luận trên cùng batch

```python
def median_latency_ms(predict_fn, repeats=15):
    predict_fn()  # warm-up
    durations = []
    for _ in range(repeats):
        start = perf_counter()
        predict_fn()
        durations.append((perf_counter() - start) * 1000)
    return float(np.median(durations))


# Dùng cùng batch probe từ development, không dùng nhãn test.
probe = X_dev.iloc[:256]
latency_all = median_latency_ms(
    lambda: baseline_final.predict_proba(probe)
)
latency_selected = median_latency_ms(
    lambda: selected_final.predict_proba(probe)
)

print("Batch rows:", len(probe))
print("All-features median batch ms:", round(latency_all, 3))
print("Selected median batch ms:", round(latency_selected, 3))
print("Feature count before:", X.shape[1])
print("Feature count after:", len(selected_names))
```

Đây là phép đo median cho một batch 256 dòng trên máy đang chạy; nó không phải p95/p99 online và không bao gồm toàn bộ chi phí tạo dữ liệu nguồn. Benchmark production cần đo end-to-end trên phần cứng, mức đồng thời, batch size và SLA đại diện.

## 9. Nếu phải tune số lượng đặc trưng: dùng nested CV

Trong ví dụ trên, \(k=14\) đã được định trước. Nếu thử \(k\in\{8,14,20,30\}\) rồi lấy giá trị có điểm CV tốt nhất, điểm cao nhất có xu hướng lạc quan vì ta đã chọn theo chính các fold đó.

Ví dụ khung nested CV cho cùng Logistic Regression:

```python
from sklearn.model_selection import GridSearchCV

inner_cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=7)
outer_cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=8)
outer_splits = list(outer_cv.split(X_dev, y_dev))


def make_search(use_selector):
    steps = [("scale", StandardScaler())]
    grid = {"model__C": [0.1, 1.0, 10.0]}

    if use_selector:
        steps.append(("select", SelectKBest(score_func=f_classif)))
        grid["select__k"] = [8, 14, 20, 30]

    steps.append((
        "model",
        LogisticRegression(
            class_weight="balanced", max_iter=2000, random_state=42
        )
    ))
    return GridSearchCV(
        Pipeline(steps),
        param_grid=grid,
        scoring="average_precision",
        cv=inner_cv,
        refit=True,
        n_jobs=1,
    )


outer_all = cross_validate(
    make_search(use_selector=False),
    X_dev, y_dev, cv=outer_splits,
    scoring="average_precision", n_jobs=1
)
outer_selected = cross_validate(
    make_search(use_selector=True),
    X_dev, y_dev, cv=outer_splits,
    scoring="average_precision", n_jobs=1
)

print("Nested AP all:", outer_all["test_score"].mean(),
      "+/-", outer_all["test_score"].std(ddof=1))
print("Nested AP selected:", outer_selected["test_score"].mean(),
      "+/-", outer_selected["test_score"].std(ddof=1))
```

Outer folds được dùng giống nhau; inner CV chọn \(C\) cho cả hai nhánh và chọn thêm \(k\) cho nhánh selected. Cần công bố không gian tìm kiếm và ngân sách tính toán vì nhánh selected có thêm tham số \(k\). Outer score mới là ước lượng ít thiên lệch hơn cho **quy trình lựa chọn**; không lấy điểm inner CV tốt nhất làm kết quả tổng quát hóa.

Với dữ liệu theo nhóm/thời gian, thay cả inner và outer splitter bằng chiến lược phù hợp. Không dùng StratifiedKFold cho chuỗi thời gian chỉ vì ví dụ này dùng phân loại độc lập.

Nếu đã dùng nested CV để chọn \(k\), đoạn dưới đây là cách fit quy trình chọn cuối trên toàn bộ development và đánh giá test. Dùng nó **thay cho** bước fit/test với \(k=14\) cố định ở phần 8.4, không chạy cả hai đường rồi chọn kết quả test cao hơn:

```python
final_search = make_search(use_selector=True)
final_search.fit(X_dev, y_dev)
final_probability = final_search.predict_proba(X_test)[:, 1]
final_prediction = (final_probability >= 0.5).astype(int)

print("Best parameters:", final_search.best_params_)
print("Final test AP:", average_precision_score(y_test, final_probability))
print("Final test ROC-AUC:", roc_auc_score(y_test, final_probability))
print("Final test balanced accuracy:",
      balanced_accuracy_score(y_test, final_prediction))
```

Ở đây `GridSearchCV.fit` chọn \(k\) và \(C\) bằng inner CV trên development; sau đó `refit=True` fit pipeline tốt nhất trên toàn development. Test chỉ đánh giá pipeline cuối đã khóa.

## 10. Độ ổn định của tập đặc trưng được chọn

Một selector có thể chọn tập cột khác nhau giữa các fold dù metric tương đương. Điều đó xảy ra khi:

- Các đặc trưng tương quan và có thể thay thế nhau.
- Tín hiệu yếu so với nhiễu hoặc số mẫu nhỏ.
- Phân phối thay đổi theo thời gian/nhóm.
- Ngưỡng hoặc số lượng \(k\) làm một số cột gần ranh giới được chọn/bỏ.

Tần suất chọn đặc trưng \(j\):

\[
f_j=\frac{1}{K}\sum_{k=1}^{K}
\mathbf{1}[j\text{ được chọn trong fold }k].
\]

Nếu \(f_j\) gần 1, đặc trưng được chọn ổn định trong các fold đã xét; nếu gần 0, nó hiếm khi được chọn. Với hai tập được chọn \(S_a,S_b\), có thể xem Jaccard:

\[
J(S_a,S_b)=\frac{|S_a\cap S_b|}{|S_a\cup S_b|}.
\]

Jaccard thấp không tự chứng minh selector tệ: hai cột tương quan có thể thay thế nhau mà dự đoán gần như không đổi. Nên xem ổn định ở cả **cấp cột, cấp nhóm ý nghĩa và metric**.

### 10.1. Thu thập tần suất được chọn trong các fold

```python
selection_counts = pd.Series(0, index=X_dev.columns, dtype=int)
fold_selected = []

for fit_pos, _ in same_splits:
    fold_model = make_selected().fit(
        X_dev.iloc[fit_pos], y_dev.iloc[fit_pos]
    )
    names = X_dev.columns[
        fold_model.named_steps["select"].get_support()
    ].tolist()
    fold_selected.append(set(names))
    selection_counts.loc[names] += 1

selection_frequency = (
    selection_counts / len(same_splits)
).sort_values(ascending=False)
print(selection_frequency)
```

Đoạn mã chỉ dùng phần train của mỗi fold để chọn cột, không xem nhãn validation. Đây là thống kê ổn định của selector với \(k\) cố định; nếu selector có hyperparameter được tune, phải lặp quy trình nested tương ứng để phản ánh đầy đủ bất định của lựa chọn.

## 11. Diễn giải kết quả và quyết định triển khai

### 11.1. Các tình huống thường gặp

| Kết quả | Cách diễn giải và bước tiếp theo |
| --- | --- |
| Metric tăng, số cột giảm, latency/RAM giảm | Tín hiệu tốt; kiểm tra ổn định, nhóm quan trọng và test cuối. |
| Metric gần như bằng nhau, chi phí giảm rõ | Tập con có thể đáng chọn nếu không mất chất lượng ở nhóm quan trọng. |
| Metric giảm nhẹ nhưng chi phí giảm rất lớn | Quyết định phụ thuộc ngưỡng chấp nhận và chi phí sai lầm; cần định nghĩa trước mức suy giảm cho phép. |
| Metric tăng trên train nhưng giảm validation | Điều tra overfit, leakage hoặc khác biệt phân phối. |
| Metric tổng tăng nhưng nhóm nhỏ giảm mạnh | Kiểm tra số mẫu, hậu quả sai lầm và yêu cầu công bằng/độ bao phủ theo nhóm. |
| Tập cột thay đổi mạnh giữa fold | Kiểm tra đặc trưng tương quan, cỡ mẫu, tín hiệu yếu và tính ổn định theo thời gian. |
| Số cột giảm nhưng latency không đổi | Có thể chi phí nằm ở tạo đặc trưng, truy vấn hoặc overhead khác, không phải model input. |

### 11.2. Đừng diễn giải danh sách được chọn như danh sách nguyên nhân

Selector cho biết đặc trưng có ích theo tiêu chí và dữ liệu đang xét, không chứng minh đặc trưng gây ra kết quả. Một cột có thể được chọn vì đại diện cho biến gây nhiễu hoặc proxy cho một quy trình. Đặc biệt với feature importance từ mô hình cây, các biến tương quan có thể chia sẻ hoặc thay thế tầm quan trọng.

Nếu cần giải thích tác động, phải dùng thiết kế nghiên cứu và phương pháp nhân quả thích hợp. Nếu cần kiểm tra tính công bằng, cần đánh giá theo nhóm và cân nhắc việc đặc trưng đại diện cho thuộc tính nhạy cảm hoặc proxy của chúng theo chính sách áp dụng.

### 11.3. Lưu lại để tái lập

Một báo cáo so sánh nên ghi:

- Phiên bản dữ liệu, schema, định nghĩa nhãn và mốc thời gian.
- Khóa quan sát và cách chia fold/group/time.
- Danh sách đặc trưng ban đầu, danh sách được chọn trong từng fold và cuối cùng.
- Phương pháp selector, tham số, thứ tự tiền xử lý và random seed.
- Mô hình, hyperparameter, metric, ngưỡng và kết quả từng fold.
- Thời gian fit, score, inference, bộ nhớ, số cột và phần chi phí tạo đặc trưng.
- Các phân tích sai số, nhóm yếu, ngoại lệ và giới hạn áp dụng.

Khi triển khai, selector và mapping phải được lưu cùng phiên bản mô hình. Nếu schema thay đổi hoặc một đặc trưng không còn sẵn có, không được âm thầm thay cột khác mà không đánh giá lại pipeline.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chọn cột trên toàn bộ dữ liệu trước khi CV | Validation đã ảnh hưởng tập cột được chọn. | Đặt selector trong pipeline của từng fold. |
| Chọn \(k\) bằng CV rồi báo chính điểm tốt nhất | Ước lượng lạc quan do lựa chọn hyperparameter. | Nested CV hoặc validation riêng và test độc lập. |
| Hai nhánh dùng split khác nhau | Chênh lệch bị nhiễu bởi thành phần mẫu. | Dùng cùng danh sách fold và seed. |
| Đồng thời đổi thuật toán, preprocessing và feature set | Không biết yếu tố nào tạo cải thiện. | Thay một yếu tố mỗi thí nghiệm hoặc thiết kế factorial rõ ràng. |
| Chỉ so accuracy | Bỏ qua lớp hiếm và chi phí sai lầm. | Chọn metric theo mục tiêu, báo precision/recall và PR. |
| Chỉ đo thời gian model.predict | Bỏ qua tạo feature, lookup và truyền dữ liệu. | Đo cả pipeline end-to-end. |
| Coi tập được chọn là ổn định/quan trọng tuyệt đối | Bỏ qua tương quan và thay thế giữa cột. | Xem tần suất chọn, Jaccard, nhóm và độ ổn định metric. |
| Dùng test để chọn lại feature | Test không còn độc lập. | Khóa lựa chọn trước khi đánh giá test. |
| Bỏ đặc trưng đắt nhưng cần thiết cho một nhóm | Metric tổng có thể che suy giảm theo phân khúc. | Phân tích sai số theo nhóm và đặt giới hạn chấp nhận. |
| Nhầm chọn đặc trưng với giải thích nhân quả | Đưa ra kết luận nguyên nhân không có bằng chứng. | Phân biệt dự đoán, giải thích và nhân quả. |

## 13. Bài tập tự luyện

### Đề bài

**Bài 1 — Thiết kế so sánh.** Bạn có 120 đặc trưng và muốn so mô hình trước/sau chọn còn 25 cột. Hãy nêu ít nhất năm thành phần phải giữ giống nhau để so sánh công bằng.

**Bài 2 — Nhận diện leakage.** Một nhóm tính tương quan của toàn bộ 10.000 dòng với nhãn, chọn 20 cột, rồi chạy 5-fold CV. Vì sao điểm CV có thể lạc quan? Sửa quy trình thế nào?

**Bài 3 — Chọn splitter.** Dữ liệu gồm nhiều giao dịch trên mỗi tài khoản, mục tiêu là dự đoán tài khoản mới chưa từng xuất hiện. Nên chia theo dòng hay theo account? Giải thích.

**Bài 4 — Tính chênh lệch.** Ba fold có AP của all-features lần lượt 0,31; 0,29; 0,32 và selected lần lượt 0,34; 0,30; 0,31. Tính chênh lệch từng fold và trung bình. Có thể kết luận chắc chắn selected luôn tốt hơn không?

**Bài 5 — Chọn metric.** Bài toán có 0,5% mẫu dương và chi phí bỏ sót cao. Vì sao accuracy không đủ? Hãy đề xuất metric và báo cáo bổ sung.

**Bài 6 — Nested CV.** Bạn thử \(k=5,10,20,40\) trên cùng 5 fold rồi báo điểm cao nhất. Điều gì bị thiên lệch? Outer CV giải quyết phần nào?

**Bài 7 — Độ ổn định.** Hai fold chọn các tập \(S_1=\{A,B,C,D\}\), \(S_2=\{A,B,E,F\}\). Tính Jaccard và nêu một nguyên nhân có thể khiến hai tập khác nhau nhưng metric tương đương.

**Bài 8 — Chi phí.** Chọn đặc trưng giảm số cột từ 100 xuống 20 và giảm model inference 5 ms, nhưng việc tạo 100 đặc trưng vẫn tốn 80 ms. Tổng chi phí giảm được bao nhiêu nếu chỉ xét hai phần này? Cần làm gì để giảm phần còn lại?

**Bài 9 — Kết quả trái chiều.** Metric tổng tăng sau chọn đặc trưng nhưng recall của nhóm tài khoản mới giảm rõ. Trước khi triển khai, bạn cần phân tích thêm điều gì?

**Bài 10 — Chọn phương pháp.** Bạn có 5.000 đặc trưng, 50.000 mẫu và cần lựa chọn nhanh trước khi thử mô hình. So sánh ngắn gọn một filter, một wrapper và một embedded method; phương pháp nào có thể làm bước sàng lọc ban đầu?

### Gợi ý đối chiếu

1. Cùng quan sát/nhãn, cùng split/fold, cùng tiền xử lý, cùng họ mô hình, cùng metric/ngưỡng, cùng ngân sách tuning và cùng môi trường đo.
2. Nhãn của fold validation đã tham gia chọn 20 cột trước khi chia, nên validation không độc lập. Đặt selector trong Pipeline và fit riêng ở mỗi fold; nếu tune số cột, dùng nested CV.
3. Chia theo `account_id` bằng GroupKFold/GroupShuffleSplit phù hợp, vì mục tiêu là tài khoản mới. Nếu chia theo dòng, giao dịch của cùng tài khoản có thể nằm ở cả train và test, làm điểm quá lạc quan.
4. \(\Delta=(+0{,}03,+0{,}01,-0{,}01)\), trung bình \(0{,}01\). Selected tốt hơn trung bình trong ví dụ nhưng không tốt hơn ở mọi fold; cần độ dao động và đánh giá thêm.
5. Accuracy có thể cao dù bỏ sót hầu hết mẫu dương. Dùng average precision/PR-AUC, recall ở mức precision hoặc ngân sách cảnh báo đã định, precision, confusion matrix và chi phí sai lầm.
6. Chọn điểm cao nhất trên cùng CV gây selection bias. Outer CV đánh giá quy trình chọn \(k\) bên trong từng outer train, giúp ước lượng tổng quát hóa ít lạc quan hơn.
7. Giao là \(\{A,B\}\), hợp là \(\{A,B,C,D,E,F\}\), nên Jaccard \(=2/6=1/3\). A/B có thể mang tín hiệu ổn định, còn C/D và E/F là các biến thay thế/tương quan.
8. Chỉ xét hai phần: trước là \(80+T\), sau là \(80+(T-5)\) ms nếu feature build không đổi; tiết kiệm **5 ms**, không phải 80%. Muốn giảm phần còn lại cần bỏ/tối ưu bước tạo các cột không còn dùng, precompute/cache hoặc cập nhật gia tăng.
9. Xem số mẫu và số dương nhóm mới, khoảng bất định, thiếu lịch sử, độ ổn định theo thời gian, nguồn dữ liệu và chi phí bỏ sót. Có thể cần tập đặc trưng/nhánh riêng hoặc đặt giới hạn metric nhóm trước khi triển khai.
10. Filter như variance/F-test/MI nhanh để sàng lọc; wrapper như RFE/sequential selection tốn nhiều lần fit; embedded như L1 chọn trong quá trình học. Có thể dùng filter làm bước đầu, nhưng phải kiểm chứng trong pipeline CV và tránh loại tín hiệu tương tác.

## Ghi nhớ

- **So sánh trước/sau chọn đặc trưng phải là một thí nghiệm có kiểm soát**: cùng dữ liệu, split, họ mô hình, metric và ngân sách đánh giá.
- **Selector phải fit bên trong pipeline và từng fold**; nếu tune số lượng/phương pháp chọn, dùng nested CV hoặc validation riêng để tránh leakage.
- Chọn cách chia theo **đơn vị tổng quát hóa**: dòng, nhóm thực thể hoặc thời gian; xử lý nhãn đến muộn và cửa sổ chồng lấn khi cần.
- Đánh giá cả **metric, sai số theo nhóm, độ ổn định tập cột và chi phí** tạo đặc trưng/fit/inference/lưu trữ.
- Ít cột hơn không tự động tốt hơn; chỉ triển khai khi lợi ích bền vững, không rò rỉ, phù hợp nhóm quan trọng và đáp ứng ngân sách vận hành.
