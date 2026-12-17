# Wrapper method với forward selection, backward elimination và RFE

Một bộ dữ liệu học máy có thể chứa hàng trăm hoặc hàng nghìn đặc trưng, nhưng không phải đặc trưng nào cũng giúp dự đoán tốt. Một số cột không liên quan đến nhãn, một số trùng lặp thông tin, một số chỉ có ích khi kết hợp với đặc trưng khác, và một số thậm chí làm mô hình học sai do nhiễu hoặc rò rỉ dữ liệu. **Chọn đặc trưng (feature selection)** tìm một tập con đặc trưng phù hợp với mục tiêu dự đoán và mô hình.

**Wrapper method** đánh giá một tập đặc trưng bằng cách huấn luyện mô hình và đo hiệu quả dự đoán của nó. Thay vì chỉ xem tương quan hoặc hệ số riêng lẻ, wrapper đặt câu hỏi: *nếu dùng tập đặc trưng này để huấn luyện mô hình, kết quả trên dữ liệu chưa thấy sẽ ra sao?* Ba cách tìm kiếm thường gặp là **forward selection**, **backward elimination** và **recursive feature elimination (RFE)**.

Trong module AI và ML, các phương pháp này thuộc bước **xây dựng đặc trưng và chuẩn bị dữ liệu** trước khi huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Wrapper có thể giúp tìm tập đặc trưng gọn hơn, nhưng chi phí tính toán cao và kết quả phụ thuộc vào mô hình, cách chia dữ liệu, chỉ số đánh giá và quy tắc tìm kiếm.

Sau bài học, người học có thể:

1. Giải thích nguyên lý wrapper method và phân biệt nó với filter method và embedded method.
2. Thực hiện **forward selection** bằng cách thêm dần đặc trưng có ích nhất theo tiêu chí đánh giá.
3. Thực hiện **backward elimination** bằng cách loại dần đặc trưng ít có ích nhất theo tiêu chí đánh giá.
4. Giải thích **RFE**: huấn luyện, xếp hạng mức quan trọng, loại đặc trưng và lặp lại.
5. Chọn estimator, scoring metric, cross-validation và tiêu chí dừng phù hợp.
6. Dùng scikit-learn để triển khai và so sánh ba cách tiếp cận.
7. Tránh data leakage, đánh giá quá lạc quan, chi phí tìm kiếm không cần thiết và mất thông tin do đặc trưng tương quan.

## 1. Feature selection và vị trí của wrapper method

Giả sử hệ thống muốn dự đoán học viên có hoàn tất khóa học hay không. Dữ liệu có các đặc trưng:

- `study_minutes`: số phút học trong cửa sổ quan sát.
- `sessions_7d`: số phiên học trong 7 ngày.
- `quiz_attempts`: số lần thử bài kiểm tra.
- `course_type`: loại khóa học.
- `device_type`: thiết bị sử dụng.
- `student_id`: mã học viên.
- `final_score`: điểm cuối khóa.

Không thể mặc định tất cả các cột đều nên đưa vào mô hình. `student_id` thường chỉ là định danh; `final_score` có thể được tạo sau thời điểm cần dự đoán nên gây **rò rỉ nhãn**; một số đặc trưng có thể gần như đo cùng một khái niệm; một số cột có thể không giúp ích.

**Feature selection** chọn một tập con \(S\) từ toàn bộ tập đặc trưng \(F\):

\[
S\subseteq F.
\]

Mục tiêu thường là cân bằng giữa:

- Chất lượng dự đoán trên dữ liệu chưa thấy.
- Số lượng và chi phí thu thập đặc trưng.
- Độ ổn định của tập được chọn khi dữ liệu thay đổi.
- Khả năng giải thích và vận hành.

Wrapper đánh giá mỗi tập \(S\) bằng một quy trình học:

\[
J(S)=\operatorname{CVScore}(\operatorname{Train}(X_S,y)),
\]

trong đó \(X_S\) là ma trận chỉ gồm các cột thuộc \(S\), còn CVScore là điểm trung bình hoặc một thống kê được định nghĩa trước trên các fold validation. Nếu chỉ số càng lớn càng tốt, ta tìm \(S\) có \(J(S)\) cao; nếu là loss thì tìm giá trị thấp.

### 1.1. Filter, wrapper và embedded khác nhau thế nào?

| Phương pháp | Cách chọn | Ví dụ | Đặc điểm |
| --- | --- | --- | --- |
| **Filter** | Đánh giá đặc trưng trước khi huấn luyện mô hình cuối | Variance threshold, tương quan, mutual information, chi-square | Nhanh, ít phụ thuộc estimator; có thể bỏ qua tương tác giữa các đặc trưng |
| **Wrapper** | Huấn luyện và đánh giá mô hình cho các tập đặc trưng ứng viên | Forward selection, backward elimination, RFE | Gắn với hiệu quả của estimator và metric; tốn tính toán |
| **Embedded** | Chọn hoặc co rút đặc trưng ngay trong quá trình học mô hình | L1/Lasso, Elastic Net, một số mô hình cây | Kết hợp huấn luyện và lựa chọn; kết quả phụ thuộc giả định của estimator |

Không có phương pháp nào luôn tốt nhất. Filter thường phù hợp để sàng lọc nhanh tập rất lớn; wrapper phù hợp khi số đặc trưng vừa phải và chất lượng theo estimator cụ thể là trọng tâm; embedded hữu ích khi estimator đã có cơ chế regularization hoặc lựa chọn đặc trưng.

## 2. Nguyên tắc đánh giá một tập đặc trưng

Wrapper không đánh giá một cột trong sự cô lập. Nó đánh giá **cả tập cột khi dùng với một estimator và một quy trình validation**.

### 2.1. Chọn estimator

Estimator là mô hình dùng để đo chất lượng tập đặc trưng, ví dụ:

- Logistic Regression cho phân loại nhị phân hoặc đa lớp.
- Linear Regression/Ridge cho hồi quy.
- Decision Tree hoặc Random Forest cho quan hệ phi tuyến.
- Một mô hình khác phù hợp với yêu cầu vận hành.

Tập đặc trưng được chọn thường phụ thuộc estimator. Một tập tốt cho Logistic Regression chưa chắc tốt cho Random Forest; không nên coi kết quả lựa chọn là chân lý độc lập với mô hình.

### 2.2. Chọn scoring metric theo mục tiêu

| Bài toán | Metric có thể dùng | Cần lưu ý |
| --- | --- | --- |
| Phân loại cân bằng, chi phí sai tương tự | Accuracy | Có thể gây hiểu lầm khi lớp mất cân bằng |
| Phân loại lớp dương hiếm | F1, Average Precision/PR-AUC, recall hoặc precision | Chọn metric theo loại lỗi cần kiểm soát |
| Xếp hạng xác suất | ROC-AUC, Average Precision | Đo khả năng xếp hạng, không tự bảo đảm calibration |
| Dự đoán xác suất có ý nghĩa | Log loss, Brier score | Phạt dự đoán xác suất sai tự tin |
| Hồi quy | MAE, RMSE, \(R^2\) | MAE bền vững hơn RMSE trước một số sai số cực đoan; \(R^2\) có thể âm trên dữ liệu kiểm tra |

Metric phải được xác định **trước khi tìm kiếm** và phù hợp với quyết định thực tế. Nếu bỏ sót học viên cần hỗ trợ tốn kém hơn gửi nhắc nhầm, recall hoặc expected cost có thể phù hợp hơn accuracy.

### 2.3. Dùng cross-validation để đánh giá

Với \(K\)-fold cross-validation, dữ liệu huấn luyện được chia thành \(K\) fold. Mỗi lần dùng \(K-1\) fold để fit và một fold để đánh giá. Điểm CV có thể là:

\[
J(S)=\frac{1}{K}\sum_{k=1}^{K}
\operatorname{Score}_k(S).
\]

CV giúp đánh giá ổn định hơn một lần chia ngẫu nhiên, nhưng không tự sửa được **leakage**, phụ thuộc nhóm hoặc thay đổi theo thời gian. Nếu nhiều dòng thuộc cùng học viên, cần GroupKFold hoặc cách chia theo nhóm. Nếu mục tiêu là dự đoán tương lai, cần time-based split.

### 2.4. Cùng một quy trình tiền xử lý trong mọi tập

Điền giá trị thiếu, chuẩn hóa, mã hóa biến phân loại và chọn đặc trưng đều có thể học tham số từ dữ liệu. Những bước này phải được **fit trong từng training fold**, rồi áp dụng lên validation fold tương ứng. Đưa toàn bộ dữ liệu vào bước chuẩn hóa hoặc chọn đặc trưng trước khi CV sẽ làm lộ thông tin validation.

Trong scikit-learn, có thể đóng gói tiền xử lý và estimator bằng **Pipeline**; khi chạy CV, mỗi fold sẽ fit pipeline trên phần train của fold đó.

## 3. Forward selection: thêm dần đặc trưng

**Forward selection** bắt đầu với tập rỗng:

\[
S_0=\varnothing.
\]

Ở mỗi vòng, thử thêm từng đặc trưng chưa được chọn vào tập hiện tại. Chọn đặc trưng tạo ra điểm đánh giá tốt nhất theo metric đã định.

Nếu \(F\) là tập tất cả đặc trưng và điểm càng cao càng tốt:

\[
f^*=\arg\max_{f\in F\setminus S_t}J(S_t\cup\{f\}),
\]

\[
S_{t+1}=S_t\cup\{f^*\}.
\]

Quy trình tiếp tục cho tới khi đạt số đặc trưng mục tiêu, không còn cải thiện đủ lớn hoặc chạm giới hạn tính toán.

### 3.1. Ví dụ minh họa từng vòng

Giả sử có bốn đặc trưng \(A,B,C,D\). Điểm CV (càng cao càng tốt) dưới đây là **số liệu giả lập để minh họa**:

| Vòng | Tập ứng viên | Điểm CV |
| --- | --- | ---: |
| 1 | {A} | 0,71 |
| 1 | {B} | **0,76** |
| 1 | {C} | 0,68 |
| 1 | {D} | 0,72 |
| 2 | {B,A} | 0,79 |
| 2 | {B,C} | **0,83** |
| 2 | {B,D} | 0,80 |
| 3 | {B,C,A} | 0,84 |
| 3 | {B,C,D} | **0,86** |

Diễn biến:

1. Vòng 1 chọn \(B\) vì đạt 0,76, cao nhất trong các tập một đặc trưng.
2. Vòng 2 chọn thêm \(C\), tạo tập \(\{B,C\}\) với điểm 0,83.
3. Vòng 3 chọn thêm \(D\), đạt 0,86.

Nếu mục tiêu là **đúng ba đặc trưng**, kết quả là \(\{B,C,D\}\). Nếu chỉ thêm khi điểm cải thiện ít nhất 0,02, vòng 3 tiếp tục vì điểm tăng 0,03 so với vòng trước. Nếu ngưỡng đặt lớn hơn 0,03, quy trình sẽ dừng tại tập \(\{B,C\}\). Cần quy định rõ cách tính mức cải thiện và điều kiện dừng trước khi chạy.

### 3.2. Ưu điểm và giới hạn

**Ưu điểm:**

- Bắt đầu với ít đặc trưng, phù hợp khi ban đầu có rất nhiều cột nghi ngờ không hữu ích.
- Dễ theo dõi thứ tự đặc trưng được thêm và điểm cải thiện.
- Có thể dừng sớm khi đạt số lượng hoặc ngưỡng cải thiện.

**Giới hạn:**

- Đặc trưng có ích khi kết hợp với một cột khác có thể bị bỏ qua nếu riêng nó không cải thiện điểm ở vòng đầu.
- Lựa chọn tham lam có thể đi vào một tập con tốt cục bộ nhưng không tốt nhất toàn cục.
- Số lần fit tăng khi số đặc trưng lớn.

Forward selection không bảo đảm tìm được tập tối ưu toàn cục. Nó chỉ tìm một đường đi qua không gian tập con theo quy tắc tham lam.

## 4. Backward elimination: loại dần đặc trưng

**Backward elimination** bắt đầu từ toàn bộ tập:

\[
S_0=F.
\]

Ở mỗi vòng, thử loại từng đặc trưng đang có và đo chất lượng tập còn lại. Nếu điểm càng cao càng tốt:

\[
f^*=\arg\max_{f\in S_t}J(S_t\setminus\{f\}),
\]

\[
S_{t+1}=S_t\setminus\{f^*\}.
\]

Nói cách khác, ta loại đặc trưng mà khi bỏ nó đi, mô hình vẫn đạt điểm tốt nhất (hoặc giảm ít nhất).

### 4.1. Ví dụ

Giả sử bốn đặc trưng \(A,B,C,D\), điểm CV giả lập:

| Vòng | Tập còn lại sau khi thử loại | Điểm CV |
| --- | --- | ---: |
| 1 | {B,C,D} (bỏ A) | **0,86** |
| 1 | {A,C,D} (bỏ B) | 0,74 |
| 1 | {A,B,D} (bỏ C) | 0,81 |
| 1 | {A,B,C} (bỏ D) | 0,84 |
| 2 | {C,D} (từ {B,C,D}, bỏ B) | 0,77 |
| 2 | {B,D} (bỏ C) | 0,82 |
| 2 | {B,C} (bỏ D) | **0,83** |

Ở vòng 1, bỏ \(A\) tạo điểm tốt nhất, nên loại \(A\). Ở vòng 2, từ \(\{B,C,D\}\), bỏ \(D\) cho điểm 0,83, cao nhất trong ba lựa chọn, nên tập còn lại là \(\{B,C\}\).

Ví dụ cho thấy backward elimination có thể bắt đầu bằng một tập lớn và tìm cách rút gọn. Tuy nhiên, nếu \(p\) rất lớn, bước đầu phải fit mô hình với tất cả đặc trưng; điều này có thể tốn bộ nhớ hoặc không khả thi.

### 4.2. Ưu điểm và giới hạn

**Ưu điểm:**

- Có thể nhận diện những đặc trưng dư thừa khi chúng được đánh giá cùng các đặc trưng khác.
- Có thể phù hợp khi số đặc trưng ban đầu vừa phải và mô hình đầy đủ dễ huấn luyện.
- Đưa ra một thứ tự loại bỏ giúp phân tích.

**Giới hạn:**

- Bắt đầu với toàn bộ đặc trưng, nên nhạy với dữ liệu nhiễu, cột định danh hoặc biến gây leakage nếu chưa xử lý.
- Một đặc trưng hữu ích khi đứng một mình có thể bị loại sớm do trùng thông tin với đặc trưng khác.
- Quyết định loại ở một vòng không được xem xét lại ở các vòng sau trong biến thể tham lam cơ bản.

### 4.3. Forward và backward không nhất thiết cho cùng kết quả

Forward chọn từ tập rỗng, backward loại từ tập đầy đủ. Do tính tham lam và phụ thuộc tương tác giữa các biến, hai đường tìm kiếm có thể kết thúc ở hai tập khác nhau, ngay cả khi dùng cùng estimator, metric và CV.

Không nên kết luận một hướng tốt hơn chỉ vì nó chọn ít cột hơn hoặc có điểm CV cao hơn trong một lần chạy. Cần so sánh trên validation độc lập hoặc quy trình nested CV.

## 5. Recursive Feature Elimination (RFE)

**RFE** cũng là một quy trình wrapper, nhưng cách loại đặc trưng khác backward elimination. Thay vì thử lần lượt loại từng cột rồi so sánh CV score của tất cả tập ứng viên ở mỗi vòng, RFE:

1. Fit estimator trên tập đặc trưng hiện tại.
2. Lấy điểm quan trọng của từng đặc trưng từ estimator (ví dụ hệ số hoặc feature importance).
3. Xếp hạng các đặc trưng theo độ quan trọng.
4. Loại một hoặc một nhóm đặc trưng có thứ hạng thấp nhất.
5. Fit lại estimator trên tập còn lại và lặp lại.

Quy trình dừng khi đạt số đặc trưng mong muốn.

### 5.1. Công thức và cơ chế

Gọi \(I_j(S_t)\) là độ quan trọng mà estimator gán cho đặc trưng \(j\) trong tập \(S_t\). RFE loại:

\[
j^*=\arg\min_{j\in S_t} I_j(S_t),
\qquad
S_{t+1}=S_t\setminus\{j^*\}.
\]

Trong hồi quy tuyến tính hoặc Logistic Regression, RFE thường dùng độ lớn hệ số theo cách triển khai của estimator để xếp hạng. Với mô hình cây, có thể dùng thuộc tính feature_importances_. Việc chọn estimator vì thế rất quan trọng: một mô hình không cung cấp coef_ hoặc feature_importances_ phù hợp sẽ không dùng trực tiếp được với RFE.

### 5.2. RFE khác backward elimination thế nào?

| Tiêu chí | Backward elimination | RFE |
| --- | --- | --- |
| Bước loại | Thử loại từng đặc trưng, đánh giá lại từng tập theo metric | Fit estimator, xếp hạng đặc trưng theo importance rồi loại |
| Căn cứ lựa chọn | Điểm dự đoán của tập sau khi loại | Importance do estimator cung cấp |
| Có cần fit nhiều lần? | Có, thường một lần cho mỗi tập ứng viên và mỗi fold CV | Có, fit lại sau mỗi bước loại |
| Phụ thuộc estimator | Có | Có, đặc biệt ở thước đo importance |
| Có nhất thiết dùng CV ở mỗi bước? | Thường có để đo chất lượng | RFE cơ bản không bắt buộc; RFECV dùng CV để chọn số lượng |

RFE không đơn giản là “backward elimination có tên khác”. RFE dựa vào **thứ hạng nội tại của estimator**, trong khi backward elimination cơ bản dựa vào việc **đo lại score khi loại từng đặc trưng ứng viên**.

### 5.3. Step: loại một hay nhiều đặc trưng?

Tham số step xác định số lượng hoặc tỷ lệ đặc trưng bị loại ở mỗi vòng, tùy thư viện/cách cấu hình:

- step bằng 1: loại từng đặc trưng, chi tiết hơn nhưng nhiều lần fit.
- step bằng 2: loại hai đặc trưng mỗi vòng trong ví dụ có đủ cột.
- step bằng 0,1: trong scikit-learn, đây là cách chỉ định loại khoảng 10% số đặc trưng ban đầu ở mỗi vòng (số lượng được làm tròn theo quy tắc triển khai).

Loại nhiều đặc trưng mỗi vòng thường nhanh hơn nhưng có thể bỏ qua tập con tốt ở giữa. Loại một cột mỗi lần chi tiết hơn, song tốn tính toán.

### 5.4. RFECV: chọn số đặc trưng bằng cross-validation

**RFECV** kết hợp RFE với cross-validation. Thay vì chỉ định trước số đặc trưng, RFECV đánh giá các kích thước tập đặc trưng qua các fold và chọn kích thước có score tốt nhất theo cấu hình.

RFECV hữu ích khi chưa biết nên giữ bao nhiêu cột. Tuy nhiên, nếu dùng RFECV để chọn số lượng rồi báo cáo chính điểm CV tốt nhất của quá trình đó như hiệu quả tổng quát hóa cuối cùng, kết quả có thể lạc quan do đã tối ưu theo các fold. Cần một **tập test độc lập hoặc nested cross-validation** để đánh giá cuối cùng.

## 6. So sánh bằng ví dụ số liệu

Giả sử có 8 đặc trưng ứng viên và dùng cùng estimator, scoring roc_auc, 5-fold CV. Bảng sau là **kết quả giả lập để minh họa cách đọc**, không phải benchmark của một bộ dữ liệu thực:

| Phương pháp | Số đặc trưng | Tập được chọn | Mean CV ROC-AUC |
| --- | ---: | --- | ---: |
| Forward selection | 4 | {A, C, D, F} | 0,842 |
| Backward elimination | 4 | {A, B, D, F} | 0,836 |
| RFE | 4 | {A, C, E, F} | 0,839 |
| Dùng toàn bộ | 8 | {A, B, C, D, E, F, G, H} | 0,840 |

Có thể nhận xét:

- Trong ví dụ, forward có điểm CV cao nhất trong ba tập con, nhưng chênh lệch chỉ khoảng 0,003 so với RFE.
- Tập con không nhất thiết tốt hơn toàn bộ đặc trưng; ở đây điểm forward chỉ nhỉnh hơn full model một lượng nhỏ.
- Một khác biệt nhỏ trong CV có thể nằm trong biến thiên do chia fold hoặc ngẫu nhiên của estimator.
- Cần đo thêm hiệu năng trên test độc lập, thời gian suy luận, độ ổn định của tập được chọn và chi phí thu thập cột.

**Không nên chỉ chọn tập có điểm cao nhất ở một lần CV** nếu chênh lệch rất nhỏ và số lượng đặc trưng giảm không tạo lợi ích vận hành rõ rệt. Có thể chọn tập gọn hơn trong phạm vi hiệu năng chấp nhận được, nhưng tiêu chí phải được xác định trước.

## 7. Chi phí tính toán và không gian tìm kiếm

Với \(p\) đặc trưng và chọn tập có \(m\) đặc trưng:

### 7.1. Forward selection

Ở vòng đầu có \(p\) tập một đặc trưng; vòng tiếp theo có \(p-1\) ứng viên; tiếp tục tới khi chọn đủ \(m\):

\[
N_{\mathrm{forward}}
=p+(p-1)+\cdots+(p-m+1)
=mp-\frac{m(m-1)}{2}.
\]

### 7.2. Backward elimination

Nếu bắt đầu với \(p\) đặc trưng và loại dần đến \(m\), mỗi vòng thử bỏ một trong số các đặc trưng còn lại. Số tập ứng viên được đánh giá là:

\[
N_{\mathrm{backward}}
=p+(p-1)+\cdots+(m+1)
=\frac{(p-m)(p+m+1)}{2}.
\]

Ví dụ \(p=4,m=2\), vòng đầu có 4 ứng viên và vòng sau có 3 ứng viên, tổng cộng 7 lần đánh giá tập. Một số cách đếm còn cộng thêm lần fit cho mô hình đầy đủ hoặc tập cuối; cần nêu rõ quy ước khi báo chi phí.

### 7.3. RFE

Nếu loại từng đặc trưng một từ \(p\) xuống \(m\), RFE cần xấp xỉ \(p-m+1\) lần fit để đánh giá các mức, tùy quy ước dừng và triển khai. Với step lớn hơn, số lần fit giảm.

### 7.4. Chi phí CV

Nếu mỗi tập ứng viên được đánh giá bằng \(K\)-fold CV, số lần fit mô hình xấp xỉ:

\[
N_{\mathrm{fit}}\approx K\times N_{\mathrm{candidate}}.
\]

Vì vậy, forward/backward kết hợp CV có thể tốn hàng trăm hoặc hàng nghìn lần fit. Nếu mỗi lần huấn luyện mất nhiều phút, wrapper có thể trở thành nút thắt lớn.

Không gian tất cả tập con có:

\[
2^p
\]

tập, chưa tính các ràng buộc số lượng. Forward, backward và RFE là các **heuristic tìm kiếm** giúp tránh duyệt toàn bộ không gian, đổi lại không bảo đảm tìm tập tối ưu toàn cục.

## 8. Những yếu tố ảnh hưởng đến kết quả chọn đặc trưng

### 8.1. Đặc trưng tương quan và thông tin thay thế

Nếu study_minutes và active_minutes gần như đo cùng một đại lượng, chọn một cột có thể khiến cột kia có vẻ không cần thiết. Một lần chia fold có thể chọn study_minutes, lần khác chọn active_minutes, trong khi hiệu quả dự đoán gần như không đổi.

Điều này không nhất thiết là lỗi. Khi các đặc trưng thay thế thông tin cho nhau, **tập được chọn có thể không ổn định dù score ổn định**. Cần phân tích tương quan, kiến thức nghiệp vụ và tần suất được chọn qua nhiều lần chia.

### 8.2. Tương tác giữa đặc trưng

Hai đặc trưng có thể không hữu ích khi xét riêng, nhưng có ích khi kết hợp. Ví dụ, số phút học chỉ có ý nghĩa khác nhau tùy loại khóa. Forward selection tham lam có thể bỏ qua cặp tương tác nếu cả hai đặc trưng không cải thiện score đủ lớn khi đứng riêng.

Có thể tạo đặc trưng tương tác theo kiến thức miền, dùng estimator học tương tác hoặc thử phương pháp tìm kiếm khác. Nhưng việc tạo thêm tương tác làm không gian tìm kiếm lớn hơn, vì vậy cần kiểm soát overfitting.

### 8.3. Thang đo và loại estimator

Với mô hình tuyến tính có regularization, thang đo ảnh hưởng đến độ lớn hệ số; cần chuẩn hóa trong pipeline trước khi dùng hệ số để xếp hạng RFE. Với mô hình cây, scaling thường không cần thiết cho việc chia nhánh, nhưng feature_importances_ có thể thiên lệch về đặc trưng có nhiều điểm chia hoặc cardinality cao.

Không nên so sánh trị tuyệt đối hệ số của các biến chưa được chuẩn hóa rồi kết luận biến có hệ số lớn nhất quan trọng nhất. Với biến phân loại one-hot, một khái niệm có thể trải thành nhiều cột; lựa chọn từng cột riêng lẻ có thể giữ một phần category mà bỏ phần còn lại. Nếu nghiệp vụ yêu cầu chọn hoặc loại **cả nhóm cột**, cần dùng group-aware selection hoặc một bước gom nhóm phù hợp.

### 8.4. Dữ liệu thiếu, category mới và tiền xử lý

Các fold có thể chứa những category khác nhau hoặc tỷ lệ thiếu khác nhau. Imputation và encoding cần được fit bên trong từng fold. Với OneHotEncoder, nên quyết định cách xử lý category chưa thấy, ví dụ handle_unknown="ignore", và kiểm tra các nhóm mới khi triển khai.

### 8.5. Mất cân bằng nhãn

Nếu lớp dương hiếm, dùng accuracy trong wrapper có thể chọn tập đặc trưng thiên về lớp đa số. Hãy chọn scoring phản ánh mục tiêu, cân nhắc class_weight, và đánh giá precision/recall, PR-AUC hoặc expected cost trên dữ liệu phù hợp với tỷ lệ vận hành.

## 9. Triển khai forward và backward bằng scikit-learn

SequentialFeatureSelector trong scikit-learn hỗ trợ hai hướng forward và backward. Ví dụ dưới dùng bộ dữ liệu Breast Cancer có sẵn trong scikit-learn, chỉ gồm đặc trưng số và nhãn nhị phân. Mục tiêu là minh họa API, không phải xây dựng mô hình y tế dùng trong thực tế.

Cài thư viện nếu môi trường chưa có:

```bash
python -m pip install scikit-learn
```

### 9.1. Tách tập trước khi chọn đặc trưng

```python
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.feature_selection import SequentialFeatureSelector
from sklearn.metrics import roc_auc_score

dataset = load_breast_cancer(as_frame=True)
X = dataset.data
y = dataset.target

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

base_estimator = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=3000),
)
```

Tập test được giữ riêng, không tham gia lựa chọn đặc trưng. StandardScaler nằm trong estimator của selector nên mỗi fold fit scaler trên phần train của fold đó, không fit trước trên toàn bộ dữ liệu.

### 9.2. Forward selection

```python
forward_selector = SequentialFeatureSelector(
    estimator=base_estimator,
    n_features_to_select=8,
    direction="forward",
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
)

forward_selector.fit(X_train, y_train)
forward_features = X_train.columns[
    forward_selector.get_support()
].tolist()

print("Forward selected:", forward_features)
```

### 9.3. Backward selection

```python
backward_selector = SequentialFeatureSelector(
    estimator=base_estimator,
    n_features_to_select=8,
    direction="backward",
    scoring="roc_auc",
    cv=cv,
    n_jobs=-1,
)

backward_selector.fit(X_train, y_train)
backward_features = X_train.columns[
    backward_selector.get_support()
].tolist()

print("Backward selected:", backward_features)
```

### 9.4. Huấn luyện và đánh giá trên test

```python
def evaluate_selected(features, X_train, X_test, y_train, y_test):
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000),
    )
    model.fit(X_train[features], y_train)
    probabilities = model.predict_proba(X_test[features])[:, 1]
    return roc_auc_score(y_test, probabilities)


forward_auc = evaluate_selected(
    forward_features, X_train, X_test, y_train, y_test
)
backward_auc = evaluate_selected(
    backward_features, X_train, X_test, y_train, y_test
)

print("Forward test ROC-AUC:", round(forward_auc, 4))
print("Backward test ROC-AUC:", round(backward_auc, 4))
```

Điểm test chỉ được tính **sau khi** đã hoàn tất lựa chọn và cố định quy trình. Không quay lại thử nhiều tập đặc trưng dựa trên cùng test rồi báo điểm cao nhất là đánh giá độc lập.

## 10. Triển khai RFE và RFECV

RFE cần estimator cung cấp coef_ hoặc feature_importances_ sau khi fit. Với Logistic Regression, ta chuẩn hóa dữ liệu rồi dùng hệ số để xếp hạng.

### 10.1. RFE với số đặc trưng cố định

```python
from sklearn.feature_selection import RFE

rfe_pipeline = make_pipeline(
    StandardScaler(),
    RFE(
        estimator=LogisticRegression(max_iter=3000),
        n_features_to_select=8,
        step=1,
    ),
    LogisticRegression(max_iter=3000),
)

rfe_pipeline.fit(X_train, y_train)
rfe_selector = rfe_pipeline.named_steps["rfe"]
rfe_features = X_train.columns[
    rfe_selector.get_support()
].tolist()

print("RFE selected:", rfe_features)

rfe_probabilities = rfe_pipeline.predict_proba(X_test)[:, 1]
rfe_auc = roc_auc_score(y_test, rfe_probabilities)
print("RFE test ROC-AUC:", round(rfe_auc, 4))
```

Trong pipeline trên, scaler được fit trên X_train, RFE chọn đặc trưng bằng estimator Logistic Regression trên dữ liệu đã chuẩn hóa, rồi Logistic Regression cuối cùng học trên các cột được giữ. Test chỉ dùng để đánh giá cuối.

### 10.2. RFECV để chọn số đặc trưng

```python
from sklearn.feature_selection import RFECV

rfecv_pipeline = make_pipeline(
    StandardScaler(),
    RFECV(
        estimator=LogisticRegression(max_iter=3000),
        step=1,
        cv=cv,
        scoring="roc_auc",
        min_features_to_select=3,
        n_jobs=-1,
    ),
    LogisticRegression(max_iter=3000),
)

rfecv_pipeline.fit(X_train, y_train)
rfecv_selector = rfecv_pipeline.named_steps["rfecv"]
rfecv_features = X_train.columns[
    rfecv_selector.get_support()
].tolist()

print("RFECV number selected:", len(rfecv_features))
print("RFECV selected:", rfecv_features)
```

RFECV dùng CV bên trong train để chọn số lượng đặc trưng. Nếu cần đánh giá hiệu năng tổng quát hóa không thiên lệch sau khi đã chọn số lượng, hãy dùng **nested CV** hoặc một test độc lập chưa tham gia lựa chọn. Ví dụ này giữ test tách biệt cho lần đánh giá cuối.

## 11. Nested cross-validation: đánh giá cả quy trình lựa chọn

Lựa chọn đặc trưng là một phần của quá trình học mô hình. Nếu chọn tập bằng CV rồi báo cáo chính điểm tốt nhất từ CV đó, điểm số có thể bị lạc quan vì thuật toán đã chọn tập dựa trên các kết quả validation.

**Nested cross-validation** dùng hai vòng:

- **Inner CV:** chọn đặc trưng, số lượng đặc trưng và siêu tham số.
- **Outer CV:** đánh giá toàn bộ quy trình đã lựa chọn trên fold chưa tham gia lựa chọn.

```mermaid
flowchart TD
    A["Toàn bộ dữ liệu phát triển"] --> B["Chia outer folds"]
    B --> C["Outer training fold"]
    B --> D["Outer validation fold"]
    C --> E["Inner CV"]
    E --> F["Chọn đặc trưng và siêu tham số"]
    F --> G["Fit pipeline trên toàn outer training"]
    G --> H["Đánh giá trên outer validation"]
    D --> H
    H --> I["Tổng hợp điểm qua các outer folds"]
```

Mỗi outer fold có một quy trình chọn đặc trưng riêng, chỉ dùng outer training. Outer validation không được tham gia quyết định tập cột. Kết quả outer CV ước lượng hiệu quả của **toàn bộ quy trình chọn và huấn luyện**, chứ không phải chỉ một tập đặc trưng cố định.

Nếu dữ liệu có nhóm, cả inner và outer split cần tôn trọng ranh giới nhóm; nếu dữ liệu theo thời gian, cần dùng cách chia phù hợp với thứ tự thời gian. Nested CV không tự sửa được leakage có sẵn trong cột đặc trưng.

### 11.1. Ví dụ khung nested CV

Đoạn mã dưới minh họa cấu trúc hai vòng với dữ liệu độc lập và phân loại nhị phân. Khi dữ liệu có nhóm hoặc thời gian, cần thay bộ chia bằng GroupKFold/GroupShuffleSplit hoặc time-based splitter tương ứng.

```python
from sklearn.model_selection import (
    StratifiedKFold,
    cross_val_score,
)
from sklearn.feature_selection import SequentialFeatureSelector
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

outer_cv = StratifiedKFold(
    n_splits=5, shuffle=True, random_state=11
)
inner_cv = StratifiedKFold(
    n_splits=4, shuffle=True, random_state=22
)

def make_selected_model():
    selector_estimator = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000),
    )
    selector = SequentialFeatureSelector(
        estimator=selector_estimator,
        n_features_to_select=8,
        direction="forward",
        scoring="roc_auc",
        cv=inner_cv,
    )
    return make_pipeline(
        selector,
        StandardScaler(),
        LogisticRegression(max_iter=3000),
    )

outer_scores = cross_val_score(
    make_selected_model(),
    X,
    y,
    cv=outer_cv,
    scoring="roc_auc",
    n_jobs=-1,
)
print("Nested CV ROC-AUC:", outer_scores.mean())
print("Outer-fold standard deviation:", outer_scores.std())
```

Trong cấu trúc này, mỗi lần outer CV fit estimator sẽ gọi selector; selector chỉ thực hiện lựa chọn bên trong phần outer training. Outer validation được giữ lại để tính điểm. Khi dữ liệu có nhóm, phải truyền groups vào bộ chia theo đúng API hỗ trợ metadata của phiên bản scikit-learn đang dùng; không được âm thầm thay bằng stratified random split nếu điều đó làm cùng học viên xuất hiện ở cả hai phía.

## 12. Chọn số lượng đặc trưng và tiêu chí dừng

Không phải lúc nào giữ nhiều đặc trưng nhất cũng tốt. Một số tiêu chí:

- **Số lượng cố định:** chọn \(m\) cột theo yêu cầu tài nguyên hoặc nghiệp vụ.
- **Ngưỡng cải thiện:** dừng nếu score không tăng ít nhất \(\delta\).
- **Ngân sách đặc trưng:** giới hạn số cột hoặc chi phí thu thập.
- **One-standard-error rule:** chọn mô hình gọn hơn có score nằm trong một sai số chuẩn so với mô hình tốt nhất, nếu cách tính và giả định phù hợp.
- **Tối ưu chi phí:** cân nhắc score dự đoán cùng chi phí thu thập, lưu trữ, độ trễ và rủi ro vận hành.

Nếu dùng metric dạng loss, chiều tối ưu phải đảo lại. Cần xác định quy tắc xử lý khi hai tập bằng điểm: ưu tiên ít cột hơn, chi phí thấp hơn, hoặc quy tắc tie-breaker ổn định.

### 12.1. Điểm CV gần nhau không có nghĩa tập đặc trưng giống nhau

Hai tập có thể đạt score tương tự nhưng chứa các biến khác nhau do tương quan. Nên báo cáo:

- Mean và độ phân tán score qua các fold.
- Số lượng đặc trưng.
- Tần suất mỗi đặc trưng được chọn qua các lần lặp hoặc bootstrap.
- Độ ổn định theo nhóm/thời gian.
- Chi phí lấy dữ liệu và khả năng có sẵn tại thời điểm dự đoán.

**Selection stability** đặc biệt quan trọng khi cần giải thích đặc trưng nào ảnh hưởng đến mô hình. Nếu các tập thay đổi mạnh khi thay seed hoặc mẫu huấn luyện, không nên diễn giải thứ hạng đặc trưng như một kết luận chắc chắn.

## 13. Các lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chọn đặc trưng trên toàn bộ dữ liệu trước khi chia train/test | Test đã ảnh hưởng lựa chọn; score quá lạc quan | Chọn trong pipeline và chỉ fit trên train/fold train |
| Dùng cùng CV để chọn và báo cáo điểm tốt nhất | Selection bias | Nested CV hoặc test độc lập |
| Dùng metric không đúng mục tiêu | Chọn tập tối ưu một tiêu chí không liên quan quyết định | Chọn scoring theo chi phí sai và yêu cầu nghiệp vụ |
| Bỏ qua nhóm hoặc thời gian | Cùng người/sự kiện liên quan xuất hiện ở train và validation | Group-aware hoặc time-aware split |
| Chuẩn hóa trước CV | Thống kê validation lọt vào preprocessing | Đặt scaler/imputer trong Pipeline |
| Dùng RFE với estimator không có importance phù hợp | Không thể xếp hạng hoặc xếp hạng không có ý nghĩa | Chọn estimator hỗ trợ coef_/feature_importances_ |
| So sánh hệ số chưa chuẩn hóa | Thứ hạng bị ảnh hưởng bởi đơn vị | Chuẩn hóa trong pipeline khi phù hợp |
| Chọn từng cột one-hot độc lập | Giữ một phần category khó diễn giải | Chọn theo nhóm cột hoặc dùng group-aware method |
| Tin feature importance tuyệt đối | Bỏ qua tương quan, tương tác và bias estimator | Kiểm tra ổn định, permutation và kiến thức miền |
| Tìm kiếm quá nhiều lần rồi chỉ giữ kết quả tốt nhất | Overfitting vào validation | Giới hạn search và đánh giá quy trình trên outer/test |
| Dùng feature tương lai | Leakage, kết quả không triển khai được | Xác định timestamp availability của từng feature |
| Chỉ nhìn điểm, không xét chi phí | Tập đặc trưng khó vận hành | Tính chi phí thu thập, độ trễ, tính sẵn có và bảo trì |

## 14. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Thực hiện forward selection bằng bảng điểm

Có bốn đặc trưng A, B, C, D. Điểm CV của các tập ứng viên:

| Tập | Score |
| --- | ---: |
| {A} | 0,70 |
| {B} | 0,76 |
| {C} | 0,73 |
| {D} | 0,68 |
| {B,A} | 0,79 |
| {B,C} | 0,82 |
| {B,D} | 0,78 |
| {B,C,A} | 0,83 |
| {B,C,D} | 0,84 |

Hãy xác định thứ tự thêm đặc trưng nếu cần chọn ba cột và giải thích tại sao đây là chiến lược tham lam.

### Bài tập 2 — Backward elimination

Bắt đầu với tập {A,B,C,D}. Điểm CV sau khi thử loại từng cột lần lượt là:

- Bỏ A: 0,84.
- Bỏ B: 0,77.
- Bỏ C: 0,81.
- Bỏ D: 0,82.

Hãy chọn cột bị loại đầu tiên. Sau đó giải thích tại sao không thể suy ra toàn bộ thứ tự loại chỉ từ bốn điểm ở vòng đầu.

### Bài tập 3 — Chọn phương pháp

Một bộ dữ liệu có 18 đặc trưng số, estimator Logistic Regression và mục tiêu là dự đoán lớp hiếm. Nhóm muốn giữ khoảng 6–8 đặc trưng.

1. Nêu một metric phù hợp hơn accuracy trong tình huống lớp hiếm.
2. Khi nào forward selection có lợi thế?
3. Khi nào backward elimination có thể phù hợp?
4. RFE cần estimator cung cấp loại thông tin nào để xếp hạng?
5. Vì sao cần giữ test tách biệt khỏi bước chọn đặc trưng?

### Bài tập 4 — Nhận diện rò rỉ và nhóm

Một học viên có nhiều bản ghi theo tuần; mục tiêu là dự đoán kết quả của học viên mới trong khóa tiếp theo. Một đặc trưng là final_score, chỉ xuất hiện sau khi khóa kết thúc; dữ liệu có student_id và cohort_id.

Hãy xác định:

1. Đặc trưng nào không được dùng ở thời điểm dự đoán?
2. Nên xem student_id và cohort_id như thế nào?
3. Cần chia dữ liệu theo nhóm nào để đánh giá đúng học viên mới hoặc cohort mới?
4. Nếu dùng nested CV, inner và outer split phải tuân thủ điều gì?

### Gợi ý tự đối chiếu

**Bài 1:** Vòng đầu chọn B (0,76). Vòng hai chọn C (0,82 so với 0,79 và 0,78). Vòng ba chọn D (0,84 so với 0,83). Tập cuối là {B,C,D}. Mỗi quyết định chỉ xét các đặc trưng chưa chọn tại vòng hiện tại, nên lựa chọn trước ảnh hưởng không gian ứng viên sau; thuật toán không quay lại thử mọi tập con.

**Bài 2:** Bỏ A vì tập {B,C,D} đạt 0,84, cao nhất trong bốn lựa chọn. Không thể suy ra thứ tự tiếp theo vì sau khi bỏ A, điểm của các tập {C,D}, {B,D}, {B,C} chưa được cung cấp; phải đánh giá lại từ tập còn lại.

**Bài 3:** Có thể dùng Average Precision/PR-AUC, recall hoặc precision tùy loại lỗi cần kiểm soát. Forward phù hợp khi muốn bắt đầu với tập gọn và thêm dần; backward phù hợp khi tập đầy đủ vừa phải và có thể fit được. RFE cần coef_ hoặc feature_importances_ từ estimator. Test phải tách biệt vì lựa chọn đặc trưng là một phần học mô hình; dùng test để chọn sẽ làm điểm test thiên lệch.

**Bài 4:** final_score xuất hiện sau khóa nên gây leakage cho dự đoán trước khóa tiếp theo. student_id là định danh, không tự động là feature; cohort_id có thể là nhóm hoặc proxy cho thời gian/đơn vị. Nếu đánh giá học viên mới, group theo student; nếu đánh giá cohort mới, group theo cohort. Nếu mục tiêu là cohort tương lai, nên kết hợp time split. Cả inner và outer CV phải giữ nguyên ranh giới nhóm/thời gian theo mục tiêu, và mọi bước chọn/tiền xử lý chỉ fit trong phần train tương ứng.

## 15. Ghi nhớ

Wrapper method chọn đặc trưng bằng cách **đánh giá mô hình trên các tập con đặc trưng**. Ba hướng chính có cách tìm kiếm khác nhau:

- **Forward selection:** bắt đầu từ tập rỗng và thêm đặc trưng có lợi nhất ở mỗi vòng.
- **Backward elimination:** bắt đầu từ tập đầy đủ và loại đặc trưng mà việc bỏ đi cho kết quả tốt nhất.
- **RFE:** fit estimator, xếp hạng đặc trưng theo importance, loại dần và huấn luyện lại.

Kết quả không chỉ phụ thuộc thuật toán tìm kiếm mà còn phụ thuộc **estimator, metric, cross-validation, preprocessing, dữ liệu và tiêu chí dừng**. Wrapper có thể cải thiện độ gọn hoặc chất lượng dự đoán, nhưng tốn tài nguyên và dễ overfit vào validation nếu lựa chọn không được đánh giá đúng.

Hãy đặt toàn bộ lựa chọn đặc trưng trong pipeline, tách test độc lập hoặc dùng nested CV, giữ ranh giới nhóm/thời gian và kiểm tra độ ổn định của tập được chọn. Mục tiêu cuối cùng là một tập đặc trưng **dự đoán tốt, có sẵn tại thời điểm sử dụng, dễ vận hành và khái quát hóa trên dữ liệu mới**.
