# Chẩn đoán overfitting và lựa chọn early stopping cho boosting

Trong chương **Mô hình tổ hợp** của học phần **AI_MACHINE_LEARNING**, boosting xây dựng một mô hình mạnh bằng cách cộng dồn nhiều weak learner theo trình tự. Mỗi vòng mới cố gắng sửa những sai số còn lại của mô hình hiện tại. Khi thêm vòng boosting, lỗi trên tập huấn luyện thường tiếp tục giảm; tuy nhiên, hiệu năng trên dữ liệu chưa thấy có thể ngừng cải thiện hoặc xấu đi. Nếu tiếp tục thêm cây sau điểm đó, mô hình có thể học cả nhiễu và những chi tiết không ổn định trong tập huấn luyện.

**Early stopping** là cách theo dõi hiệu năng trên một tập validation trong quá trình boosting và dừng khi mô hình không còn cải thiện đủ lâu. Mục tiêu là chọn số vòng boosting phù hợp với khả năng tổng quát hóa, thay vì chỉ tối đa hóa độ khớp trên train. Để dùng đúng, cần hiểu learning curves, chọn metric phù hợp, xác định patience và min_delta, giữ test độc lập, đồng thời kiểm tra các nguyên nhân khác có thể làm validation dao động.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này giúp lựa chọn điểm dừng và độ phức tạp của boosting bằng bằng chứng thực nghiệm, đồng thời hiểu giới hạn của early stopping trong quy trình phát triển mô hình.

Sau bài học, bạn có thể:

1. Giải thích cách boosting cộng dồn weak learner và vì sao số vòng ảnh hưởng độ phức tạp.
2. Nhận biết dấu hiệu overfitting từ learning curves của train và validation.
3. Chọn metric theo bài toán phân loại, hồi quy và mức độ mất cân bằng lớp.
4. Giải thích best iteration, patience, min_delta và stopping iteration.
5. Thiết kế train/validation/test split để early stopping không rò rỉ dữ liệu.
6. Kết hợp early stopping với learning rate, tree depth, regularization và subsampling.
7. Thực hiện early stopping có kiểm soát bằng Python/scikit-learn.
8. Đánh giá hiệu năng cuối cùng và tính ổn định của điểm dừng qua nhiều lần chia dữ liệu.

## 1. Boosting học theo từng vòng như thế nào?

Boosting là một họ phương pháp ensemble xây dựng mô hình tuần tự. Ở mỗi vòng, mô hình mới được thêm vào để cải thiện dự đoán hiện tại. Với một dạng gradient boosting cho bài toán hồi quy, mô hình cộng có thể viết:

$$
F_M(x)=F_0(x)+\eta\sum_{m=1}^{M}h_m(x),
$$

trong đó:

- $F_0(x)$ là mô hình khởi tạo.
- $h_m(x)$ là weak learner ở vòng $m$, thường là một cây quyết định nhỏ.
- $\eta$ là learning rate (shrinkage), điều chỉnh mức đóng góp của mỗi learner.
- $M$ là tổng số vòng boosting.

Trong gradient boosting tổng quát, weak learner mới được fit để xấp xỉ hướng giảm của loss, thường thông qua negative gradient hoặc pseudo-residual. Với phân loại, đầu ra cộng có thể là logit hoặc score; xác suất được suy ra qua hàm liên kết như sigmoid hoặc softmax.

### 1.1. Vì sao thêm cây có thể vừa tốt hơn vừa xấu hơn?

Ở giai đoạn đầu, mô hình còn thiếu khả năng biểu diễn quy luật. Thêm cây thường giúp:

- Giảm bias bằng cách học thêm các cấu trúc mà mô hình hiện tại chưa mô tả.
- Sửa các vùng có residual hoặc gradient lớn.
- Cải thiện loss và metric trên cả train lẫn validation.

Sau nhiều vòng, mô hình có thể bắt đầu học những chi tiết riêng của train:

- Nhiễu đo lường và nhãn sai.
- Ngoại lệ không đại diện cho quần thể.
- Các tương tác ngẫu nhiên chỉ xuất hiện trong mẫu.
- Những nhóm rất nhỏ không lặp lại ở dữ liệu mới.

Khi đó train loss vẫn có thể giảm nhưng validation loss dừng giảm hoặc tăng. Đây là một dấu hiệu thường gặp của overfitting.

### 1.2. Số vòng boosting là một phần của độ phức tạp

Nếu mỗi learner là một cây có độ sâu tối đa $D$, tăng số vòng $M$ thường tăng số cây và số phép chia có thể tham gia dự đoán. Một mô hình có nhiều cây nông vẫn có thể biểu diễn quan hệ phức tạp khi các cây cộng dồn.

Không nên xem số vòng là tham số duy nhất quyết định overfitting. Độ sâu cây, số mẫu tối thiểu ở lá, learning rate, regularization, subsampling và số lượng feature cũng ảnh hưởng độ phức tạp.

### 1.3. Learning rate và số vòng có quan hệ với nhau

Learning rate nhỏ làm mỗi cây đóng góp ít hơn, thường cần nhiều vòng hơn để đạt chất lượng tương tự. Learning rate lớn có thể học nhanh hơn nhưng dễ tạo bước cập nhật mạnh và nhạy với cấu hình.

Một quy tắc thực hành phổ biến là thử learning rate nhỏ hơn cùng với số vòng tối đa lớn hơn, sau đó dùng validation và early stopping để chọn điểm dừng. Đây là điểm bắt đầu cho benchmark, không phải định luật đảm bảo learning rate nhỏ luôn tốt hơn.

## 2. Overfitting là gì trong boosting?

Overfitting xảy ra khi mô hình phù hợp quá sát dữ liệu huấn luyện, bao gồm cả nhiễu hoặc chi tiết ngẫu nhiên, khiến chất lượng trên dữ liệu mới giảm.

### 2.1. Phân biệt train fit và generalization

| Quan sát | Diễn giải có thể có |
| --- | --- |
| Train loss giảm, validation loss giảm | Mô hình vẫn đang học tín hiệu có ích. |
| Train loss giảm, validation loss gần như đi ngang | Cải thiện tổng quát hóa đã chậm hoặc đạt plateau. |
| Train loss giảm, validation loss tăng liên tục | Có dấu hiệu overfitting sau một điểm nào đó. |
| Cả train và validation loss đều cao | Có thể underfitting, feature yếu hoặc mô hình chưa phù hợp. |
| Validation dao động mạnh giữa các vòng | Tập validation nhỏ/nhiễu, metric không ổn định hoặc mô hình có variance cao. |

Một khoảng cách train–validation lớn có thể gợi ý overfitting, nhưng cần xem cả mức tuyệt đối của metric, kích thước dữ liệu, cách chia tập và sự biến động qua nhiều split.

### 2.2. Learning curves theo số vòng

Learning curve cho boosting thường vẽ metric theo số cây hoặc iteration:

- Trục ngang: số vòng boosting đã thêm.
- Trục dọc: loss hoặc metric trên train và validation.

Với loss cần tối thiểu hóa, đường train thường giảm khi thêm vòng. Đường validation ban đầu có thể giảm, đạt cực tiểu, rồi tăng. Điểm validation loss thấp nhất là một ứng viên cho best iteration.

Với metric cần tối đa hóa như ROC-AUC hoặc Average Precision, best iteration là điểm đạt giá trị validation cao nhất. Cần ghi rõ chiều tối ưu để tránh chọn nhầm.

### 2.3. Minh họa hình dạng đường học

~~~text
Loss
 ^
 |  Train  \________________________
 |
 |  Validation \____
 |                  \___
 |                      \___/-------
 |                          ^
 |                    Best iteration
 +------------------------------------> Boosting rounds
~~~

Đây là hình dạng minh họa: validation loss giảm ở giai đoạn đầu, đạt vùng tốt nhất rồi tăng hoặc dao động; train loss tiếp tục giảm. Trong thực tế, validation không nhất thiết tạo thành một đường cong trơn.

### 2.4. Không phải mọi validation loss tăng đều là overfitting

Validation metric có thể dao động do:

- Tập validation nhỏ hoặc có ít mẫu của lớp hiếm.
- Một số mẫu khó có ảnh hưởng lớn đến metric.
- Boosting có yếu tố ngẫu nhiên do subsampling hoặc feature sampling.
- Metric như AUC hoặc Average Precision thay đổi theo thứ hạng của một số mẫu.
- Dữ liệu có nhóm hoặc thời gian nhưng split chưa đại diện.

Không nên dừng chỉ vì một vòng validation xấu hơn vòng trước. Patience cho phép mô hình tiếp tục một số vòng để phân biệt dao động ngắn hạn với xu hướng không cải thiện.

## 3. Early stopping hoạt động như thế nào?

Early stopping theo dõi một metric trên validation sau mỗi vòng hoặc mỗi nhóm vòng boosting. Khi metric không cải thiện đủ lâu, quá trình huấn luyện dừng lại và mô hình ở điểm tốt nhất được giữ lại hoặc được khôi phục.

### 3.1. Best iteration

Giả sử validation log loss theo iteration:

| Iteration | Validation log loss |
| ---: | ---: |
| 50 | 0,48 |
| 100 | 0,39 |
| 150 | 0,34 |
| 200 | 0,32 |
| 250 | 0,33 |
| 300 | 0,35 |

Trong bảng này, best iteration là 200 vì validation log loss thấp nhất. Nếu mô hình tiếp tục tăng số vòng, train loss có thể vẫn giảm nhưng validation log loss đang xấu đi.

Best iteration không nhất thiết là iteration cuối cùng đã được huấn luyện. Nếu thuật toán dừng ở 280 vì patience, mô hình tốt nhất vẫn có thể là vòng 200.

### 3.2. Patience

**Patience** là số vòng liên tiếp (hoặc số lần đánh giá liên tiếp) cho phép metric không cải thiện trước khi dừng.

Ví dụ:

- Best validation loss hiện tại ở iteration 200.
- Patience = 30.
- Nếu không có cải thiện đủ lớn trong 30 vòng tiếp theo, dừng.

Patience lớn:

- Ít nhạy với dao động ngắn hạn.
- Có cơ hội phục hồi nếu validation metric tạm thời xấu đi.
- Tốn thêm thời gian và có thể tiếp tục học quá lâu.

Patience nhỏ:

- Dừng sớm hơn, tiết kiệm tài nguyên.
- Có thể dừng nhầm khi metric nhiễu hoặc cải thiện chậm.

Đơn vị patience phụ thuộc thư viện: có API đếm boosting rounds, có API đánh giá theo chu kỳ hoặc theo số lần validation được kiểm tra. Cần đọc đúng ý nghĩa tham số.

### 3.3. min_delta hoặc tolerance

**min_delta** là mức cải thiện tối thiểu được xem là có ý nghĩa khi so với best score trước đó.

Với loss cần giảm, một cải thiện được chấp nhận nếu:

$$
L_{\mathrm{best}}-L_{\mathrm{current}}>\delta,
$$

trong đó $\delta$ là min_delta.

Với metric cần tăng, điều kiện tương ứng:

$$
S_{\mathrm{current}}-S_{\mathrm{best}}>\delta.
$$

Nếu min_delta quá nhỏ, những thay đổi rất nhỏ do nhiễu có thể liên tục reset patience. Nếu quá lớn, cải thiện nhỏ nhưng có ích có thể bị bỏ qua. Chọn tolerance dựa trên thang đo metric và mức dao động thực nghiệm.

Một số thư viện gọi tham số này là tol, min_delta hoặc dùng quy tắc cải thiện mặc định; không phải API nào cũng cung cấp cùng một cơ chế.

### 3.4. Stopping iteration và best iteration

Hai giá trị cần phân biệt:

- **Best iteration:** vòng có validation score tốt nhất theo quy tắc theo dõi.
- **Stopping iteration:** vòng mà thuật toán thực sự dừng sau khi patience hết.

Ví dụ best iteration = 240, stopping iteration = 280. Mô hình được chọn nên sử dụng trạng thái tại vòng 240, nếu thư viện hỗ trợ khôi phục best model hoặc lưu lại checkpoint tương ứng.

Một số thư viện tự lưu best iteration; một số chỉ báo điểm dừng và yêu cầu người dùng chỉ định số vòng khi dự đoán hoặc cắt mô hình. Hãy kiểm tra hành vi cụ thể, tránh vô tình dùng toàn bộ cây sau best iteration.

### 3.5. Early stopping không thay thế regularization

Early stopping giới hạn số vòng boosting. Nó không sửa được mọi nguyên nhân overfitting. Một cây đơn lẻ quá sâu vẫn có thể overfit ngay từ đầu; feature leakage vẫn làm validation score giả tạo; nhãn nhiễu vẫn ảnh hưởng quá trình học.

Nên kết hợp early stopping với cấu hình learner và regularization phù hợp.

## 4. Chọn metric để theo dõi

Early stopping tối ưu metric được chỉ định trên validation. Nếu chọn metric không phù hợp, điểm dừng có thể tốt theo con số được theo dõi nhưng không phục vụ mục tiêu nghiệp vụ.

### 4.1. Phân loại nhị phân

| Metric | Chiều tối ưu | Khi hữu ích |
| --- | --- | --- |
| Log loss | Thấp hơn | Cần chất lượng xác suất và phạt dự đoán tự tin nhưng sai. |
| ROC-AUC | Cao hơn | Đánh giá khả năng xếp hạng giữa hai lớp trên nhiều ngưỡng. |
| Average Precision / PR-AUC | Cao hơn | Quan tâm lớp dương hiếm và chất lượng precision–recall. |
| Accuracy | Cao hơn | Chi phí lỗi tương đối cân bằng và phân phối lớp phù hợp. |
| F1 | Cao hơn | Cần cân bằng precision và recall tại một ngưỡng cụ thể. |

Với dữ liệu mất cân bằng, accuracy có thể ít thông tin. ROC-AUC vẫn có thể trông tốt khi lớp dương rất hiếm; Average Precision thường giúp thấy rõ hơn chất lượng truy xuất lớp dương. Nếu đầu ra xác suất dùng để ra quyết định, log loss và calibration có thể quan trọng hơn accuracy.

F1 phụ thuộc ngưỡng phân loại. Nếu ngưỡng mặc định 0,5 không phù hợp, theo dõi F1 tại ngưỡng đó có thể làm điểm dừng phụ thuộc một chính sách ngưỡng chưa được chọn đúng. Trong trường hợp này, có thể theo dõi log loss hoặc ranking metric, rồi chọn threshold riêng trên validation theo quy trình không rò rỉ.

### 4.2. Phân loại nhiều lớp

Với nhiều lớp, cần xác định cách tổng hợp metric:

- Macro average: tính metric từng lớp rồi lấy trung bình, mỗi lớp có trọng số như nhau.
- Weighted average: trung bình theo số mẫu mỗi lớp.
- Micro average: cộng gộp TP/FP/FN trước khi tính.
- Multiclass log loss: đánh giá xác suất cho toàn bộ lớp.

Nếu mục tiêu quan tâm lớp hiếm, macro metric hoặc metric riêng cho lớp đó có thể phù hợp hơn weighted average. Cần cố định cách tính giữa các lần thử.

### 4.3. Hồi quy

| Metric | Chiều tối ưu | Đặc điểm |
| --- | --- | --- |
| RMSE | Thấp hơn | Phạt sai số lớn mạnh hơn do bình phương. |
| MAE | Thấp hơn | Dễ diễn giải theo đơn vị mục tiêu, ít nhạy hơn RMSE với ngoại lệ. |
| Huber loss | Thấp hơn | Kết hợp hành vi bình phương ở sai số nhỏ và tuyến tính ở sai số lớn. |
| $R^2$ | Cao hơn | So sánh mức giải thích biến thiên, có thể âm trên validation/test. |

Metric nên gắn với chi phí sai số. Nếu sai số lớn đặc biệt nghiêm trọng, RMSE có thể phù hợp. Nếu cần sai số điển hình dễ diễn giải, MAE có thể hữu ích. Nếu mục tiêu có ngoại lệ và muốn giảm ảnh hưởng của chúng, cân nhắc metric robust.

### 4.4. Metric cần cùng chiều với mục tiêu

Một số thư viện sử dụng quy ước score càng lớn càng tốt; với loss, có thể trả về negative loss. Khi đọc kết quả, cần kiểm tra chiều tối ưu. Nếu so sánh sai dấu, có thể chọn iteration tệ nhất.

Ví dụ, scikit-learn scorer cho loss thường có tên dạng neg_log_loss hoặc neg_mean_squared_error để phù hợp quy ước maximize. Trong khi đó, hàm log_loss trực tiếp trả giá trị càng thấp càng tốt.

### 4.5. Chọn một metric chính

Không nên thay metric theo dõi giữa các thử nghiệm sau khi đã xem kết quả test. Nên:

1. Xác định mục tiêu nghiệp vụ.
2. Chọn một metric chính để chọn best iteration.
3. Theo dõi một số metric phụ để hiểu trade-off.
4. Ghi rõ chiều tối ưu và cách average.
5. Chọn iteration bằng validation, rồi đánh giá test độc lập.

Nếu metric chính và metric phụ đưa ra kết luận khác nhau, cần quyết định theo mục tiêu đã xác định trước và giải thích sự đánh đổi.

## 5. Thiết kế train, validation và test

Early stopping cần một tập dữ liệu để theo dõi. Tập đó không được dùng để fit gradient/weak learners trong vòng huấn luyện đang được đánh giá; nếu không, metric theo dõi không còn là ước lượng độc lập cho quá trình chọn iteration.

### 5.1. Vai trò từng tập

| Tập dữ liệu | Vai trò | Được dùng để làm gì? |
| --- | --- | --- |
| Train | Học mô hình | Fit weak learners, tính gradient/residual và ước lượng tham số. |
| Validation | Chọn cấu hình | Theo dõi metric, early stopping, chọn hyperparameter và threshold. |
| Test | Đánh giá cuối | Ước lượng hiệu năng trên dữ liệu chưa dùng để chọn mô hình. |

Validation có thể được dùng nhiều lần để lựa chọn iteration và hyperparameter. Vì vậy, khi thử quá nhiều cấu hình trên cùng validation, kết quả validation cũng có thể bị overfit theo quá trình lựa chọn. Test độc lập giúp kiểm tra cuối, nhưng nếu liên tục xem test và quay lại điều chỉnh, test cũng mất tính độc lập.

### 5.2. Quy trình split cơ bản

Với dữ liệu IID và bài toán phân loại, có thể:

1. Giữ một phần dữ liệu làm test ngay từ đầu.
2. Chia phần còn lại thành train và validation.
3. Fit boosting trên train và theo dõi validation.
4. Chọn best iteration và cấu hình.
5. Refit mô hình với số vòng đã chọn trên train + validation nếu quy trình cho phép.
6. Đánh giá mô hình refit đúng một lần trên test.

Khi refit trên train + validation, số vòng đã chọn từ split train/validation được dùng làm số vòng cố định. Refit có nhiều dữ liệu hơn nên đường học có thể khác; cần hiểu đây là quy trình ước lượng thực dụng, không phải bảo đảm điểm tối ưu tuyệt đối.

### 5.3. Dữ liệu theo thời gian

Nếu dự đoán tương lai từ lịch sử, split ngẫu nhiên có thể làm lộ thông tin thời gian. Nên chia theo thứ tự:

~~~text
Thời gian  -------------------------------------------->
[ Train ]       [ Validation ]       [ Test ]
Học mô hình     Chọn iteration       Đánh giá cuối
~~~

Ví dụ dự đoán khách hàng rời dịch vụ trong tháng tới:

- Train: các quan sát có mốc dự đoán ở những tháng cũ.
- Validation: giai đoạn kế tiếp, dùng chọn iteration.
- Test: giai đoạn mới hơn, dùng đánh giá cuối.

Feature ở mỗi mốc phải chỉ sử dụng thông tin đã có tại thời điểm dự đoán. Nếu dữ liệu có độ trễ ghi nhận, cần dùng availability time thay vì chỉ event time.

### 5.4. Dữ liệu có nhóm

Nếu nhiều hàng thuộc cùng một khách hàng, thiết bị, bệnh nhân hoặc cửa hàng, chia ngẫu nhiên theo hàng có thể đưa các quan sát cùng thực thể vào cả train và validation. Validation khi đó đánh giá dự đoán cho thực thể đã biết, không phải cho thực thể mới.

Nếu deployment cần tổng quát hóa sang nhóm mới, dùng group split. Nếu cần dự đoán tương lai cho nhóm đã biết, dùng time split nhưng phải mô phỏng đúng lịch sử sẵn có.

### 5.5. Không dùng test để early stopping

Đây là lỗi nghiêm trọng: theo dõi test metric từng iteration rồi dừng tại iteration tốt nhất trên test sẽ dùng test để lựa chọn mô hình. Metric test báo cáo sau đó không còn là ước lượng độc lập.

Test chỉ nên được mở ở bước đánh giá cuối cùng sau khi đã chốt:

- Số vòng boosting.
- Learning rate và cấu trúc weak learner.
- Regularization.
- Metric chính.
- Threshold hoặc calibration (nếu có).

### 5.6. Preprocessing và leakage

Nếu có imputation, scaling, encoding, feature selection hoặc target encoding, các bước học tham số phải được fit trên train. Validation và test chỉ được transform bằng trạng thái đã học từ train theo đúng quy trình.

Với boosting dựa trên cây, scaling thường không bắt buộc cho feature số, nhưng imputation, encoding và feature selection vẫn có thể gây leakage. Các feature tổng hợp theo thời gian cũng phải được tính point-in-time.

### 5.7. Validation quá nhỏ

Validation nhỏ khiến metric biến động lớn. Với lớp hiếm, một vài mẫu có thể làm Average Precision hoặc recall thay đổi mạnh. Patience lớn không thể khắc phục việc validation không đại diện.

Có thể:

- Tăng kích thước validation nếu dữ liệu cho phép.
- Dùng stratified split cho phân loại IID.
- Dùng group/time split đúng mục tiêu thay vì cố stratify gây rò rỉ.
- Lặp lại đánh giá qua nhiều fold hoặc nhiều giai đoạn.
- Báo cáo độ dao động của best iteration, không chỉ một con số.

## 6. Early stopping và các tham số regularization khác

Early stopping kiểm soát số vòng boosting, nhưng cần xem cùng các tham số điều chỉnh độ phức tạp của từng weak learner và mức cập nhật.

### 6.1. Learning rate

Learning rate $\eta$ điều chỉnh mức đóng góp của mỗi cây:

$$
F_m(x)=F_{m-1}(x)+\eta h_m(x).
$$

Learning rate nhỏ thường tạo cập nhật thận trọng, có thể cần nhiều vòng hơn. Learning rate lớn có thể đạt train fit nhanh nhưng nhạy với nhiễu và cấu hình cây.

Khi giảm learning rate, cần tăng max number of estimators đủ lớn để mô hình có cơ hội học. Nếu giới hạn max_iter quá thấp, early stopping không thể tìm được điểm tối ưu thật vì đã chạm trần vòng lặp.

### 6.2. Độ sâu cây và số lá

Weak learner quá sâu có thể học tương tác phức tạp và nhóm nhỏ ngay ở từng vòng. Những tham số kiểm soát:

- max_depth: độ sâu tối đa.
- max_leaf_nodes: số lá tối đa.
- min_samples_leaf: số mẫu tối thiểu ở lá.
- min_samples_split: số mẫu tối thiểu để chia nút.
- max_features: số feature được xét khi tìm phép chia, tùy thuật toán.

Cây nông thường làm mỗi bước cập nhật đơn giản hơn. Cây sâu hơn tăng khả năng biểu diễn nhưng cũng tăng rủi ro overfit và chi phí suy luận.

### 6.3. Subsampling

Stochastic gradient boosting dùng một phần mẫu ở mỗi vòng (subsample < 1) để fit learner. Subsampling có thể giảm variance và tạo regularization, đồng thời giảm công việc mỗi vòng trong một số triển khai.

Đổi lại, quá trình học có thêm ngẫu nhiên và validation curve có thể dao động. Cần cố định random seed khi so sánh và thử nhiều seed nếu muốn đánh giá độ ổn định.

### 6.4. Regularization và ràng buộc khác

Tùy thư viện, boosting có thể hỗ trợ:

- L1/L2 regularization trên leaf weights.
- Minimum child weight hoặc minimum data in leaf.
- Gamma/minimum split loss.
- Feature subsampling.
- Row subsampling.
- Monotonic constraints.
- Maximum leaves hoặc maximum depth.

Tên tham số và ý nghĩa khác nhau giữa XGBoost, LightGBM, CatBoost và scikit-learn. Cần tham khảo API của thư viện đang dùng, không chuyển nguyên giá trị tham số giữa các framework.

### 6.5. Kết hợp tham số một cách có hệ thống

Một trình tự thử nghiệm có thể là:

1. Chọn baseline với cây nông và learning rate vừa phải.
2. Chọn metric và split validation phù hợp.
3. Đặt max_estimators đủ lớn và dùng early stopping.
4. Điều chỉnh max_depth/num_leaves và min_samples_leaf.
5. Thử learning rate nhỏ hơn cùng patience phù hợp.
6. Thử subsampling hoặc regularization khác.
7. So sánh cả validation metric, best iteration, gap train–validation và chi phí.

Không nên tăng số vòng để chữa mọi trường hợp underfitting. Nếu cả train và validation đều kém, nguyên nhân có thể là feature, nhãn, loss, learning rate, độ sâu learner hoặc thiếu dữ liệu.

## 7. Chọn patience và min_delta trong thực tế

Không có một cặp patience/min_delta phù hợp mọi bài toán. Cần hiểu cách metric biến động và tốc độ cải thiện.

### 7.1. Patience theo số vòng

Nếu validation được kiểm tra sau mỗi vòng, patience = 50 nghĩa là cho phép 50 vòng liên tiếp không có cải thiện được chấp nhận. Nếu kiểm tra mỗi 10 vòng, patience = 5 lần kiểm tra cũng tương đương khoảng 50 vòng kể từ lần cải thiện gần nhất.

Hãy ghi rõ patience tính theo iteration hay lần đánh giá. Với một số thư viện, early stopping được gọi sau mỗi boosting round; với quy trình tự viết, người dùng có thể chỉ đánh giá theo batch vòng.

### 7.2. Chọn patience từ độ nhiễu

Patience cần đủ dài để không dừng bởi dao động ngắn hạn. Có thể bắt đầu bằng một giá trị vừa phải, vẽ validation curve rồi xem:

- Độ dài các đoạn metric dao động trước khi phục hồi.
- Số vòng từ khi đạt best score đến lúc xu hướng xấu đi rõ.
- Tác động của patience lên thời gian và best iteration.
- Độ ổn định giữa các random seed/fold.

Patience không nên được chọn chỉ vì một con số thường gặp trong ví dụ trên mạng.

### 7.3. Chọn min_delta theo thang metric

Ví dụ với log loss quanh 0,4, min_delta = 0,0001 có thể xem thay đổi rất nhỏ là cải thiện. Nhưng với metric có độ phân giải khác, cùng min_delta không còn ý nghĩa.

Một cách thực hành:

1. Đo mức dao động tự nhiên của validation metric qua các vòng hoặc seed.
2. Chọn tolerance đủ lớn để bỏ qua cải thiện nhỏ hơn nhiễu.
3. Kiểm tra xem best iteration có thay đổi quá nhiều khi thay min_delta không.
4. Báo cáo sensitivity của kết quả với một vài giá trị hợp lý.

Nếu min_delta lớn đến mức chỉ cải thiện đáng kể mới được tính, thuật toán có thể dừng trước khi metric đạt cực tiểu thực. Vì vậy cần kiểm tra learning curve và không coi tham số này là lựa chọn thuần kỹ thuật.

### 7.4. Metric plateau

Nếu validation score gần như không đổi trong thời gian dài, có thể mô hình đã đạt plateau. Trong trường hợp này:

- Thêm nhiều vòng có thể chỉ tăng chi phí.
- Có thể giảm learning rate để thử cải thiện tinh hơn.
- Có thể điều chỉnh learner hoặc feature nếu train/validation đều chưa tốt.
- Nếu validation đã đạt yêu cầu nghiệp vụ, có thể chọn mô hình đơn giản hơn trong vùng hiệu năng tương đương.

### 7.5. Nhiều metric theo dõi

Một số framework hỗ trợ nhiều evaluation metrics. Cần xác định metric nào điều khiển early stopping. Nếu metric chính là log loss nhưng framework mặc định dừng theo metric cuối cùng trong danh sách, kết quả có thể khác dự kiến.

Ghi rõ:

- Tên tập validation.
- Danh sách metric và thứ tự.
- Metric nào dùng để early stop.
- Minimize hay maximize.
- Best iteration và stopping iteration.

## 8. Early stopping trong cross-validation

Một validation split đơn lẻ có thể tạo best iteration phụ thuộc cách chia. Cross-validation giúp đánh giá độ biến động và giảm phụ thuộc vào một split.

### 8.1. Early stopping theo từng fold

Với K-fold:

1. Mỗi fold dùng K-1 phần làm train fold.
2. Phần còn lại làm validation fold.
3. Huấn luyện boosting và early stop riêng cho fold đó.
4. Ghi best iteration, validation metric và thời gian.
5. Tổng hợp kết quả qua các fold.

Mỗi fold có thể có best iteration khác nhau do phân phối mẫu, độ khó và nhiễu. Nên báo cáo trung vị/trung bình cùng độ phân tán, không chỉ một fold.

### 8.2. Chọn số vòng cuối

Một cách thực hành là lấy median hoặc mean của best iteration qua các fold làm số vòng tham khảo, rồi fit mô hình cuối trên toàn bộ dữ liệu phát triển với số vòng cố định đó. Cách tổng hợp phụ thuộc framework và thiết kế đánh giá.

Nếu dữ liệu có thứ tự thời gian, dùng time-series/rolling validation thay cho K-fold ngẫu nhiên. Nếu có nhóm, dùng group cross-validation.

### 8.3. Nested cross-validation

Nếu cần ước lượng hiệu năng của toàn bộ quy trình chọn hyperparameter và early stopping, nested cross-validation có thể được dùng:

- Inner folds: chọn learning rate, depth, regularization và số vòng.
- Outer folds: đánh giá cấu hình được chọn trên dữ liệu chưa tham gia chọn tham số.

Nested CV tốn tài nguyên hơn nhưng giúp giảm thiên lệch lựa chọn khi dữ liệu không có test set đủ lớn hoặc cần một ước lượng hiệu năng đáng tin cậy.

### 8.4. Không cộng dồn validation vào train một cách tùy tiện

Sau khi dùng validation để chọn iteration, có thể refit trên train + validation với số vòng cố định. Nhưng không được tiếp tục dùng chính tập đã gộp để theo dõi early stopping rồi báo cáo metric trên nó như validation độc lập.

Nếu cần early stop khi refit cuối, phải có một validation mới hoặc dùng quy trình CV thích hợp. Nếu không, hãy cố định số vòng đã chọn và giữ test độc lập.

## 9. Thực hành Python: early stopping với scikit-learn

Ví dụ dưới đây dùng GradientBoostingClassifier và warm_start để thêm cây theo từng nhóm 10 vòng. Sau mỗi nhóm, mô hình được đánh giá bằng log loss trên validation. Nếu không có cải thiện đủ lớn sau một số lần kiểm tra liên tiếp, vòng lặp dừng. Sau đó mô hình được fit lại trên toàn bộ dữ liệu phát triển với số vòng tốt nhất đã chọn.

**Lưu ý:** patience trong ví dụ được đếm theo lần kiểm tra, mỗi lần cách nhau 10 vòng boosting. Vì vậy patience = 6 tương đương tối đa khoảng 60 vòng kể từ lần cải thiện được chấp nhận gần nhất.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import log_loss, roc_auc_score, accuracy_score
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=6000,
    n_features=24,
    n_informative=10,
    n_redundant=6,
    weights=[0.88, 0.12],
    class_sep=1.0,
    flip_y=0.03,
    random_state=42,
)

# Giu test rieng, khong dung de chon iteration.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=7,
    stratify=y,
)

# Chia phan development thanh train va validation.
X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.20,
    random_state=11,
    stratify=y_dev,
)

step_size = 10
max_estimators = 1000
patience_checks = 6
min_delta = 1e-4

model = GradientBoostingClassifier(
    loss="log_loss",
    learning_rate=0.05,
    n_estimators=step_size,
    max_depth=2,
    min_samples_leaf=10,
    subsample=1.0,
    random_state=42,
    warm_start=True,
)

best_loss = np.inf
best_iteration = 0
checks_without_improvement = 0
history = []

for n_estimators in range(
    step_size, max_estimators + 1, step_size
):
    model.set_params(n_estimators=n_estimators)
    model.fit(X_train, y_train)

    valid_proba = model.predict_proba(X_valid)
    valid_loss = log_loss(
        y_valid,
        valid_proba,
        labels=model.classes_,
    )
    valid_auc = roc_auc_score(
        y_valid,
        valid_proba[:, 1],
    )
    history.append({
        "iteration": n_estimators,
        "valid_log_loss": valid_loss,
        "valid_roc_auc": valid_auc,
    })

    if valid_loss < best_loss - min_delta:
        best_loss = valid_loss
        best_iteration = n_estimators
        checks_without_improvement = 0
    else:
        checks_without_improvement += 1

    if checks_without_improvement >= patience_checks:
        break

print("Best iteration:", best_iteration)
print("Best validation log loss:", best_loss)
print("Stopping iteration:", model.n_estimators)

# Refit tren train + validation voi so vong da chon.
X_final = np.concatenate([X_train, X_valid], axis=0)
y_final = np.concatenate([y_train, y_valid], axis=0)

final_model = GradientBoostingClassifier(
    loss="log_loss",
    learning_rate=0.05,
    n_estimators=best_iteration,
    max_depth=2,
    min_samples_leaf=10,
    subsample=1.0,
    random_state=42,
)
final_model.fit(X_final, y_final)

# Chi danh gia test sau khi da chot mo hinh.
test_proba = final_model.predict_proba(X_test)
test_pred = final_model.predict(X_test)

print("Test log loss:", log_loss(
    y_test, test_proba, labels=final_model.classes_
))
print("Test ROC-AUC:", roc_auc_score(y_test, test_proba[:, 1]))
print("Test accuracy:", accuracy_score(y_test, test_pred))
~~~

### 9.1. Vì sao dùng warm_start?

Với warm_start=True, các lần gọi fit tiếp theo có thể giữ những cây đã có và thêm cây mới khi tăng n_estimators. Nhờ đó, ví dụ dừng được quá trình thêm cây theo từng nhóm thay vì fit lại từ đầu sau mỗi lần kiểm tra.

Đây là minh họa cho API GradientBoostingClassifier của scikit-learn. Hành vi warm start và các tham số có thể khác giữa phiên bản hoặc estimator; cần kiểm tra tài liệu của phiên bản đang cài.

### 9.2. Diễn giải best và stopping iteration

- best_iteration là số cây tại lần validation log loss cải thiện đủ min_delta và đạt giá trị tốt nhất được ghi nhận.
- model.n_estimators sau vòng lặp là stopping iteration cuối cùng đã được huấn luyện.
- Hai giá trị có thể khác nhau vì patience cho phép thử thêm các vòng sau best iteration.
- final_model được fit lại trên train + validation với số cây bằng best_iteration.

Refit trên nhiều dữ liệu hơn có thể tạo ra mô hình khác với mô hình tại best iteration trên train ban đầu. Đây là cách dùng số vòng đã chọn làm hyperparameter cuối; test độc lập đánh giá quy trình này.

### 9.3. Cách dùng early stopping tích hợp

Một số estimator trong scikit-learn có hỗ trợ early stopping tích hợp qua tham số như n_iter_no_change, validation_fraction và tol. Ví dụ với HistGradientBoostingClassifier:

~~~python
from sklearn.ensemble import HistGradientBoostingClassifier

hist_model = HistGradientBoostingClassifier(
    learning_rate=0.08,
    max_iter=1000,
    max_leaf_nodes=15,
    early_stopping=True,
    validation_fraction=0.15,
    n_iter_no_change=20,
    tol=1e-4,
    random_state=42,
)
hist_model.fit(X_train, y_train)

print("Iterations used:", hist_model.n_iter_)
~~~

Ở ví dụ này estimator tự dành một phần dữ liệu truyền vào fit làm validation nội bộ. Nếu dữ liệu cần group split hoặc time split, không nên mặc định validation_fraction ngẫu nhiên phù hợp; cần dùng một API cho phép truyền validation đúng thiết kế hoặc tự xây quy trình theo dõi.

## 10. Khác biệt giữa các thư viện boosting

Các framework đều có khái niệm theo dõi validation và dừng sớm, nhưng API, cách lưu best iteration và cách chọn metric có thể khác.

| Framework | Cơ chế thường gặp | Điểm cần kiểm tra |
| --- | --- | --- |
| scikit-learn GradientBoosting | n_iter_no_change, validation_fraction, tol hoặc warm_start tự quản lý. | Validation nội bộ có phù hợp split không; số vòng đã dùng và cách refit. |
| scikit-learn HistGradientBoosting | early_stopping, validation_fraction, n_iter_no_change, tol. | Quy tắc tự bật/tắt early stopping theo phiên bản và quy mô dữ liệu. |
| XGBoost | eval_set và early_stopping_rounds/callback tùy API phiên bản. | Dataset validation, metric theo dõi, best_iteration và iteration_range khi predict. |
| LightGBM | Validation set và callback early_stopping. | Metric nào điều khiển dừng, first_metric_only và best_iteration. |
| CatBoost | eval_set, early_stopping_rounds hoặc od_wait; use_best_model tùy cấu hình. | Overfitting detector, best iteration và mô hình được giữ lại. |

### 10.1. Không giả định các framework trả cùng một mô hình

Một số API tự cắt model về best iteration; một số lưu thêm cây đến stopping iteration và yêu cầu người dùng chỉ định số vòng khi predict. Một số API có thể theo dõi nhiều metric và chọn metric cuối cùng hoặc metric được chỉ định. Đọc kết quả và tài liệu của đúng phiên bản thư viện trước khi triển khai.

### 10.2. Kiểm tra best iteration khi dự đoán

Nếu framework báo best_iteration nhưng vẫn giữ các cây sau đó, cần xác nhận hàm predict mặc định có tự giới hạn ở best iteration hay không. Nếu không, dự đoán có thể dùng cả các vòng sau điểm tốt nhất và làm kết quả kém hơn validation score đã chọn.

Lưu cùng mô hình:

- Best iteration.
- Stopping iteration.
- Metric và chiều tối ưu.
- Patience/tolerance.
- ID hoặc thời điểm của validation set.
- Phiên bản framework và cấu hình.

## 11. Chẩn đoán khi early stopping cho kết quả bất thường

Early stopping là một phép chọn mô hình dựa trên validation. Nếu kết quả bất thường, cần kiểm tra cả dữ liệu, metric, cấu hình learner và hành vi của thư viện.

### 11.1. Dừng rất sớm

Nếu mô hình dừng sau rất ít vòng:

- Learning rate có thể quá lớn.
- Learner quá sâu hoặc quá linh hoạt.
- Validation metric nhiễu.
- Patience quá nhỏ.
- min_delta/tol quá lớn.
- Validation phân phối khác train.
- Có lỗi trong chiều tối ưu metric.

Kiểm tra learning curve trước khi tăng patience. Nếu validation loss xấu ngay từ đầu, có thể cấu hình mô hình hoặc dữ liệu chưa phù hợp; cho thêm nhiều vòng không nhất thiết giúp ích.

### 11.2. Luôn chạm max_estimators

Nếu quá trình luôn dừng vì đạt giới hạn số vòng tối đa chứ không phải patience:

- Max_estimators có thể quá thấp.
- Learning rate nhỏ cần nhiều vòng hơn.
- Validation vẫn đang cải thiện tại vòng cuối.

Tăng giới hạn có thể hợp lý nếu tài nguyên cho phép, nhưng cần quan sát xem validation có tiếp tục cải thiện và train–validation gap ra sao. Không tăng vô hạn chỉ để giảm train loss.

### 11.3. Best iteration dao động mạnh giữa các split

Nếu best iteration ở các fold rất khác nhau, có thể:

- Dữ liệu có nhiều nhóm độ khó khác nhau.
- Validation size nhỏ.
- Phân phối thay đổi theo thời gian.
- Metric nhạy với một số mẫu.
- Mô hình có variance cao.

Hãy xem phân phối best iteration, metric và nhóm mẫu của từng fold. Có thể cần thêm dữ liệu, thay đổi split hoặc regularization. Không nên lấy trung bình best iteration mà không kiểm tra nguyên nhân biến động.

### 11.4. Train và validation đều kém

Đây có thể là underfitting hoặc vấn đề dữ liệu:

- Feature không chứa đủ tín hiệu.
- Nhãn không nhất quán hoặc có nhiều noise.
- Learning rate quá nhỏ trong giới hạn vòng hiện tại.
- Cây quá nông hoặc regularization quá mạnh.
- Loss/metric không phù hợp mục tiêu.
- Pipeline có lỗi xử lý feature.

Early stopping không tự sửa được underfitting. Cần xem train metric, baseline đơn giản, chất lượng nhãn và feature.

### 11.5. Validation tốt bất thường

Validation score cao vượt xa kỳ vọng có thể do:

- Rò rỉ target hoặc feature được tạo sau thời điểm dự đoán.
- Các mẫu trùng/near-duplicate xuất hiện ở train và validation.
- Cùng thực thể hoặc nhóm bị chia sang cả hai tập trong khi deployment cần nhóm mới.
- Preprocessing hoặc feature selection fit trên toàn bộ dữ liệu.
- Validation được dùng nhiều lần để chọn cấu hình đến mức overfit.

Khi validation quá tốt, hãy audit data lineage và cách split trước khi kết luận mô hình xuất sắc.

### 11.6. Metric chọn iteration khác metric nghiệp vụ

Ví dụ chọn iteration theo log loss nhưng nghiệp vụ ưu tiên recall ở một ngưỡng cố định. Hai metric có thể chọn iteration khác nhau. Cần quyết định trước metric nào là mục tiêu chính, metric nào chỉ là chẩn đoán, và threshold được chọn trong giai đoạn nào.

Không nên chọn metric sau khi đã xem test để có con số đẹp hơn.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Theo dõi metric trên train để early stop | Không đo được khả năng tổng quát hóa. | Dùng validation độc lập với train. |
| Dùng test làm eval_set | Test bị dùng để lựa chọn mô hình. | Giữ test chỉ cho đánh giá cuối. |
| Dừng ngay sau một vòng metric xấu | Nhạy với nhiễu ngắn hạn. | Dùng patience và xem learning curve. |
| Patience quá lớn | Tốn thời gian và có thể tiếp tục fit nhiễu. | Chọn theo độ dao động metric và SLA. |
| min_delta không cùng thang metric | Bỏ qua cải thiện hoặc reset patience vì nhiễu. | Chọn tolerance theo metric và validation noise. |
| Nhầm best iteration với stopping iteration | Dự đoán bằng các vòng sau best point. | Lưu cả hai và xác minh hành vi predict. |
| Max_estimators quá thấp | Chạm giới hạn trước khi tìm được plateau. | Theo dõi việc dừng do patience hay do trần vòng. |
| Chỉ tối ưu accuracy với lớp hiếm | Mô hình có thể bỏ sót lớp dương. | Cân nhắc PR-AUC, recall, log loss hoặc cost. |
| Dùng split ngẫu nhiên cho dữ liệu thời gian | Rò rỉ tương lai và validation lạc quan. | Dùng time-based split và feature point-in-time. |
| Dùng random split khi cần nhóm mới | Cùng thực thể xuất hiện ở cả train và validation. | Dùng group split phù hợp mục tiêu. |
| Refit trên train+validation rồi vẫn báo validation cũ | Validation không còn độc lập với mô hình cuối. | Dùng số vòng cố định, test độc lập hoặc validation mới. |
| Chỉ báo best iteration, không báo metric | Không biết điểm dừng có thực sự tốt. | Báo metric, split, patience và độ biến động. |
| Xem early stopping là giải pháp duy nhất chống overfit | Bỏ qua độ sâu, regularization, leakage và nhãn nhiễu. | Kết hợp kiểm soát learner và audit dữ liệu. |
| So sánh cấu hình với seed/split khác nhau | Chênh lệch có thể do ngẫu nhiên. | Giữ split/seed cố định rồi đánh giá thêm nhiều seed. |

## 13. Bài tập tự luyện

### Bài 1 — Đọc learning curve

Một mô hình boosting có kết quả:

| Iteration | Train log loss | Validation log loss |
| ---: | ---: | ---: |
| 50 | 0,42 | 0,46 |
| 100 | 0,31 | 0,37 |
| 150 | 0,24 | 0,33 |
| 200 | 0,19 | 0,32 |
| 250 | 0,15 | 0,34 |
| 300 | 0,12 | 0,37 |

a. Best iteration theo validation log loss là bao nhiêu?

b. Từ iteration nào có dấu hiệu validation bắt đầu xấu đi?

c. Vì sao train log loss tiếp tục giảm không đủ để kết luận mô hình tốt hơn?

### Bài 2 — Patience

Validation loss tốt nhất hiện tại ở vòng 120. Patience = 4. Các lần kiểm tra sau đó ở vòng 130, 140, 150 và 160 đều không cải thiện đủ min_delta.

a. Thuật toán dừng ở vòng nào nếu kiểm tra theo mô tả?

b. Best iteration là bao nhiêu?

c. Nếu vòng 150 có cải thiện lớn hơn min_delta, patience được xử lý thế nào?

### Bài 3 — Min_delta

Best validation loss hiện tại là 0,4000; min_delta = 0,001.

a. Validation loss mới là 0,3995 có được tính là cải thiện không?

b. Validation loss mới là 0,3988 có được tính là cải thiện không?

c. Vì sao min_delta quá nhỏ có thể khiến early stopping phản ứng với nhiễu?

### Bài 4 — Chọn metric

Một bài toán phát hiện gian lận có 0,5% mẫu dương. Accuracy của mô hình là 99,6%, nhưng recall chỉ 10%.

a. Vì sao accuracy gây hiểu nhầm?

b. Nêu hai metric nên theo dõi thêm.

c. Nếu cần xác suất để tính chi phí kỳ vọng, metric nào hữu ích?

### Bài 5 — Split dữ liệu

Một hệ thống dự đoán khách hàng rời dịch vụ tháng tới. Dữ liệu có nhiều snapshot của cùng một khách hàng trong nhiều tháng.

a. Vì sao random split theo hàng có thể gây leakage?

b. Đề xuất cách chia train/validation/test theo thời gian.

c. Feature ở snapshot tháng T cần tuân theo điều kiện nào?

### Bài 6 — Learning rate và số vòng

Hai cấu hình:

- A: learning_rate = 0,1, best iteration = 120.
- B: learning_rate = 0,03, best iteration = 420.

Metric validation của B tốt hơn một chút.

a. Vì sao B có thể cần nhiều vòng hơn?

b. Có thể kết luận B luôn tốt hơn không?

c. Cần so sánh thêm những yếu tố nào?

### Bài 7 — Chẩn đoán early stopping

Một mô hình luôn dừng ở max_estimators = 300, trong khi validation loss vẫn giảm ở vòng cuối.

a. Điều này có nghĩa patience đã kích hoạt không?

b. Có thể thử điều chỉnh gì?

c. Cần theo dõi điều gì để tránh tiếp tục tăng vòng khi đã overfit?

### Bài 8 — Refit cuối cùng

Bạn dùng train để fit boosting, validation để chọn best iteration = 250, sau đó refit trên train + validation với 250 vòng. Test chưa được sử dụng.

a. Vì sao quy trình này hợp lý?

b. Có được tiếp tục theo dõi test loss để quyết định tăng lên 300 vòng không?

c. Những thông tin nào cần lưu để tái tạo mô hình?

### Gợi ý tự đối chiếu

1. (a) 200. (b) Sau 200, validation loss tăng ở 250 và 300. (c) Train loss đo độ khớp với dữ liệu đã học, không đo trực tiếp khả năng tổng quát hóa.
2. (a) Dừng sau lần kiểm tra thứ tư không cải thiện, tại vòng 160. (b) Best iteration vẫn là 120. (c) Nếu vòng 150 cải thiện đủ min_delta, patience reset về 0 và best iteration cập nhật thành 150.
3. (a) Không, mức giảm 0,0005 nhỏ hơn min_delta. (b) Có, mức giảm 0,0012 vượt min_delta. (c) Những dao động rất nhỏ có thể reset patience dù không có cải thiện ổn định.
4. (a) Lớp âm chiếm gần như toàn bộ dữ liệu, mô hình dự đoán âm hầu hết vẫn đạt accuracy cao. (b) Average Precision/PR-AUC và recall hoặc precision theo ngưỡng. (c) Log loss và kiểm tra calibration hữu ích cho xác suất; cần kết hợp cost matrix.
5. (a) Snapshot cùng khách hàng có thể xuất hiện ở cả hai tập, làm mô hình thấy lịch sử gần trùng. (b) Train dùng giai đoạn cũ, validation giai đoạn kế tiếp, test giai đoạn mới hơn. (c) Chỉ dùng thông tin có sẵn tại thời điểm dự đoán T, không dùng dữ liệu tương lai hoặc ghi nhận sau T.
6. (a) Learning rate nhỏ tạo bước cập nhật nhỏ nên cần nhiều learner. (b) Không; cần so sánh nhiều split, metric, thời gian, độ ổn định và chi phí. (c) P95 latency, số cây, độ sâu, train–validation gap, calibration và chi phí inference.
7. (a) Không nhất thiết; có thể đã chạm trần vòng trước khi patience hết. (b) Tăng max_estimators nếu còn tài nguyên và kiểm tra learning curve. (c) Theo dõi validation metric, train–validation gap, patience và test độc lập cuối cùng.
8. (a) Validation được dùng chọn vòng, rồi số vòng được cố định khi refit trên nhiều dữ liệu hơn. (b) Không; dùng test để chọn vòng sẽ biến test thành validation. (c) Lưu dữ liệu/split version, feature pipeline, seed, hyperparameters, best iteration, metric, framework version và model artifact.

## 14. Checklist trước khi chốt early stopping

- [ ] Đã hiểu số vòng boosting và learning rate tác động đến mô hình?
- [ ] Đã xem learning curves của cả train và validation?
- [ ] Đã chọn metric phù hợp mục tiêu và mất cân bằng lớp?
- [ ] Đã xác định chiều tối ưu của metric?
- [ ] Đã chọn patience theo đơn vị vòng/lần đánh giá rõ ràng?
- [ ] min_delta/tol phù hợp thang đo và độ nhiễu của metric?
- [ ] Đã phân biệt best iteration và stopping iteration?
- [ ] max_estimators đủ lớn để không cắt ngang quá trình cải thiện?
- [ ] Validation không được dùng để fit learner hoặc preprocessing?
- [ ] Test giữ độc lập, không dùng cho early stopping hay tuning?
- [ ] Split phù hợp thời gian/nhóm và kịch bản deployment?
- [ ] Đã kiểm tra learning rate, độ sâu cây, leaf constraints và regularization?
- [ ] Đã đánh giá best iteration qua nhiều fold/seed khi cần?
- [ ] Đã xác minh predict dùng đúng số vòng tốt nhất?
- [ ] Đã lưu metric, patience, min_delta, split ID, seed và phiên bản thư viện?

## 15. Tổng kết

Boosting cộng dồn weak learners theo từng vòng. Thêm cây thường giúp giảm lỗi train, nhưng sau một điểm mô hình có thể học nhiễu và làm hiệu năng validation xấu đi. **Early stopping** theo dõi một metric trên validation, lưu best iteration và dừng sau một số lần không cải thiện đủ lớn theo patience/min_delta.

Chất lượng điểm dừng phụ thuộc thiết kế validation và metric. Dữ liệu IID có thể dùng stratified split; dữ liệu theo thời gian hoặc nhóm cần split mô phỏng đúng deployment. Test phải được giữ độc lập để đánh giá cuối cùng. Learning rate, độ sâu cây, số mẫu ở lá, subsampling và regularization vẫn cần được kiểm soát cùng early stopping.

Khi chốt mô hình, hãy báo cả best iteration, stopping iteration, metric validation, metric test, độ biến động qua split và chi phí vận hành. **Early stopping là một công cụ chọn độ phức tạp bằng validation, không phải bảo đảm tự động chống mọi dạng overfitting hay thay thế việc kiểm tra dữ liệu và mô hình.**
