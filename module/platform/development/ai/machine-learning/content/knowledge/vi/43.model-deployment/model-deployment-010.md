# Xác định tiêu chí huấn luyện lại và vòng phản hồi dữ liệu

## Mục tiêu học tập

Mô hình được triển khai không đứng yên trong khi dữ liệu, hành vi người dùng, quy trình nghiệp vụ và môi trường vận hành tiếp tục thay đổi. Một mô hình từng hoạt động tốt có thể suy giảm theo thời gian. Tuy nhiên, huấn luyện lại quá thường xuyên cũng gây tốn kém, làm tăng rủi ro phát hành và thậm chí khiến chất lượng kém đi nếu dữ liệu mới chưa đủ tin cậy.

Sau bài học, bạn có thể:

1. Phân biệt retraining, fine-tuning, model refresh và online learning.
2. Nhận diện các trigger huấn luyện lại theo lịch, dữ liệu, chất lượng và nghiệp vụ.
3. Phân biệt covariate shift, label shift, concept drift và lỗi chất lượng dữ liệu.
4. Chọn metric, baseline, cửa sổ quan sát và ngưỡng cảnh báo phù hợp.
5. Xử lý độ trễ nhãn và đánh giá mô hình trên cohort đã đủ thời gian trưởng thành.
6. Nhận biết selective labels, feedback bias và nguy cơ tự củng cố dự đoán cũ.
7. Thiết kế vòng phản hồi từ prediction log đến nhãn thực tế, dataset và model candidate.
8. Tạo tập huấn luyện theo point-in-time correctness và chia dữ liệu theo thời gian.
9. So sánh champion và challenger, triển khai canary, rollback và giám sát sau phát hành.
10. Xây dựng chính sách retraining có thể giải thích, kiểm toán và vận hành ổn định.

Bài thuộc chương **Triển khai mô hình** trong module **AI_MACHINE_LEARNING**. Module này chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, huấn luyện và đánh giá mô hình. Huấn luyện lại là một phần của vòng đời triển khai: dữ liệu và kết quả vận hành quay trở lại quy trình phát triển để xác định khi nào cần tạo phiên bản mô hình mới.

## 1. Vì sao phải xác định tiêu chí huấn luyện lại?

Sau khi triển khai, mô hình tiếp tục nhận dữ liệu mới. Một số thay đổi có thể làm mô hình kém phù hợp:

- Cơ cấu khách hàng thay đổi.
- Hành vi giao dịch hoặc sử dụng dịch vụ thay đổi.
- Quy trình nghiệp vụ hoặc chính sách thay đổi.
- Thiết bị, cảm biến hoặc nguồn dữ liệu được thay thế.
- Cách gán nhãn hoặc định nghĩa mục tiêu thay đổi.
- Feature pipeline bị lỗi hoặc dữ liệu đến muộn.

Nếu không có giám sát, tổ chức có thể tiếp tục dùng mô hình đã suy giảm. Nhưng nếu cứ thấy dữ liệu thay đổi là huấn luyện lại, mô hình có thể học theo nhiễu tạm thời, nhãn chưa hoàn chỉnh hoặc một giai đoạn bất thường.

Một chính sách retraining tốt cần trả lời:

1. Tín hiệu nào cho biết mô hình hoặc dữ liệu cần được xem xét?
2. Tín hiệu đó có đủ mạnh và kéo dài đủ lâu không?
3. Có đủ nhãn đáng tin cậy để đánh giá không?
4. Dữ liệu mới có phù hợp để huấn luyện không?
5. Model candidate có thực sự tốt hơn champion trên đánh giá độc lập không?
6. Nếu candidate gây vấn đề, hệ thống có thể rollback không?

### 1.1. Huấn luyện lại không đồng nghĩa với triển khai ngay

Một trigger thường chỉ nên mở quy trình xem xét hoặc tạo candidate. Candidate vẫn phải qua kiểm tra dữ liệu, huấn luyện, đánh giá, kiểm thử và phát hành.

Phân biệt ba hành động:

- **Alert:** báo có thay đổi cần điều tra.
- **Train candidate:** tạo mô hình mới trong môi trường phát triển hoặc staging.
- **Promote:** cho phép candidate thay thế champion trong production sau khi đạt điều kiện.

Không nên gộp cả ba thành một hành động tự động duy nhất.

## 2. Phân biệt retraining, refresh và online learning

Các thuật ngữ liên quan đến cập nhật mô hình thường được dùng gần nhau nhưng có ý nghĩa khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Retraining | Huấn luyện lại mô hình trên tập dữ liệu cập nhật, thường chạy lại toàn bộ quy trình | Huấn luyện lại mô hình churn bằng dữ liệu khách hàng mới |
| Fine-tuning | Tiếp tục huấn luyện từ một checkpoint hoặc mô hình đã có | Cập nhật mô hình văn bản bằng dữ liệu gán nhãn mới |
| Model refresh | Cách gọi vận hành cho việc phát hành một phiên bản model mới; có thể dùng retraining hoặc fine-tuning | Phát hành model v13 thay cho v12 |
| Online learning | Cập nhật tham số theo từng mẫu hoặc mini-batch khi dữ liệu đến | Bộ phân loại cập nhật trọng số theo các nhãn mới |
| Feature refresh | Cập nhật feature hoặc trạng thái đầu vào mà không thay đổi tham số mô hình | Tính lại số giao dịch 30 ngày gần nhất |

Online learning không phải lúc nào cũng là lựa chọn tốt. Nó cần kiểm soát thứ tự dữ liệu, nhãn đến muộn, khả năng quên kiến thức cũ, kiểm thử và rollback tham số. Với nhiều hệ thống, retraining theo lịch hoặc theo sự kiện có kiểm soát dễ kiểm toán hơn.

## 3. Những loại thay đổi cần theo dõi

### 3.1. Covariate shift

Covariate shift xảy ra khi phân phối feature thay đổi:

\[
P_{\text{new}}(X)\ne P_{\text{train}}(X).
\]

Ví dụ, hệ thống thương mại điện tử có nhiều khách hàng mới đến từ một kênh tiếp thị khác. Phân phối số lần truy cập, thiết bị và giá trị giỏ hàng thay đổi.

Covariate shift không tự động có nghĩa chất lượng dự đoán đã giảm. Nếu quan hệ giữa X và Y vẫn ổn định và vùng dữ liệu mới có đủ hỗ trợ, mô hình có thể vẫn hoạt động tốt.

### 3.2. Label shift

Label shift xảy ra khi phân phối nhãn thay đổi:

\[
P_{\text{new}}(Y)\ne P_{\text{train}}(Y),
\]

trong khi giả định phân phối feature có điều kiện theo nhãn gần như ổn định:

\[
P_{\text{new}}(X\mid Y)\approx P_{\text{train}}(X\mid Y).
\]

Ví dụ, tỷ lệ giao dịch gian lận tăng trong một giai đoạn. Tỷ lệ score cao có thể tăng theo, nhưng cần nhãn thực tế để xác định mô hình có mất chất lượng hay chỉ đang quan sát một prevalence mới.

### 3.3. Concept drift

Concept drift xảy ra khi quan hệ giữa feature và nhãn thay đổi:

\[
P_{\text{new}}(Y\mid X)\ne P_{\text{train}}(Y\mid X).
\]

Ví dụ, hành vi mua hàng trước đây dự báo tốt khả năng rời bỏ dịch vụ, nhưng sau khi doanh nghiệp thay đổi chính sách chăm sóc, cùng hành vi đó không còn gắn với churn như trước.

Concept drift thường ảnh hưởng trực tiếp đến khả năng dự đoán. Tuy nhiên, để xác nhận cần nhãn đủ tin cậy và so sánh theo thời gian.

### 3.4. Data quality drift và pipeline failure

Không phải mọi thay đổi phân phối đều là drift tự nhiên. Có thể có lỗi:

- Đơn vị đo đổi từ đồng sang nghìn đồng.
- Một trường dữ liệu bị null hàng loạt.
- Timestamp chuyển timezone.
- Category mới không được encoder xử lý.
- Join làm nhân đôi bản ghi.
- Feature được tính bằng cửa sổ sai.
- Nguồn dữ liệu ngừng gửi một loại sự kiện.

Đây là vấn đề chất lượng dữ liệu hoặc pipeline. Cần sửa nguyên nhân trước khi huấn luyện lại; nếu không, candidate có thể học chính lỗi đó.

### 3.5. Thay đổi mục tiêu nghiệp vụ

Đôi khi dữ liệu vẫn ổn định nhưng mục tiêu đã thay đổi. Ví dụ:

- Trước đây tối ưu accuracy, nay chi phí false negative cao hơn.
- Định nghĩa khách hàng churn được đổi từ 60 ngày không hoạt động sang 90 ngày.
- Chính sách xét duyệt hoặc quy tắc vận hành thay đổi.

Đây không chỉ là drift. Có thể cần định nghĩa lại target, metric, threshold hoặc toàn bộ bài toán trước khi retrain.

## 4. Các nhóm trigger huấn luyện lại

Không nên phụ thuộc vào một tín hiệu duy nhất. Có thể tổ chức trigger thành các nhóm sau.

### 4.1. Trigger theo lịch (scheduled retraining)

Huấn luyện lại theo chu kỳ cố định:

- Hàng tuần khi dữ liệu và hành vi thay đổi nhanh.
- Hàng tháng với các mô hình kinh doanh có nhịp thay đổi vừa phải.
- Hàng quý với hệ thống ổn định và chi phí huấn luyện cao.

Ưu điểm:

- Dễ lập kế hoạch tài nguyên.
- Có nhịp kiểm tra và đánh giá định kỳ.
- Không cần đợi một detector phát hiện drift.

Hạn chế:

- Có thể retrain dù không có thay đổi đáng kể.
- Có thể phản ứng chậm nếu suy giảm xảy ra ngay sau một lần chạy.
- Chu kỳ ngắn quá làm tăng chi phí và rủi ro phát hành.

Scheduled retraining nên là thời điểm xem xét dữ liệu và candidate, không nhất thiết là lệnh tự động promote.

### 4.2. Trigger theo dữ liệu (data-driven)

Có thể tạo alert khi:

- Phân phối feature lệch khỏi baseline.
- Tỷ lệ missing hoặc invalid tăng.
- Tỷ lệ category chưa biết tăng.
- Feature freshness giảm.
- Tỷ lệ bản ghi bị loại tăng.
- Cơ cấu nhóm hoặc nguồn dữ liệu thay đổi.

Data drift là lý do để điều tra. Nếu chưa có nhãn, không nên kết luận chất lượng mô hình đã suy giảm chỉ từ feature drift.

### 4.3. Trigger theo hiệu năng (performance-driven)

Khi nhãn đã có, theo dõi metric trên dữ liệu gần đây:

- Accuracy, precision, recall, F1 hoặc metric nghiệp vụ.
- MAE, RMSE hoặc loss trong hồi quy.
- Log loss, Brier score và calibration.
- Metric theo lớp, nhóm hoặc nguồn dữ liệu.

Ví dụ, nếu recall giảm dưới ngưỡng tối thiểu trong hai cohort đã đủ nhãn, có thể mở quy trình huấn luyện candidate.

Phải cố định định nghĩa metric, threshold và cách lấy mẫu giữa baseline với giai đoạn hiện tại. Không so sánh hai metric được tính trên hai population khác nhau mà không xem xét khác biệt đó.

### 4.4. Trigger theo nghiệp vụ (business-driven)

Một mô hình có thể chưa giảm metric tổng thể nhưng không còn đáp ứng yêu cầu vận hành:

- Chi phí xử lý cảnh báo tăng.
- Tỷ lệ khách hàng phản hồi tiêu cực tăng.
- Tỷ lệ chuyển đổi giảm.
- Tỷ lệ human override tăng.
- Một nhóm nghiệp vụ mới cần hỗ trợ.
- Chính sách hoặc quy định thay đổi.

Business KPI chịu ảnh hưởng của nhiều yếu tố ngoài mô hình. Cần dùng phân tích phù hợp để xác định phần suy giảm có liên quan đến model hay do quy trình, sản phẩm, giá cả hoặc kênh phân phối.

### 4.5. Trigger theo tuổi mô hình hoặc ngân sách rủi ro

Một số tổ chức yêu cầu đánh giá lại mô hình sau một khoảng thời gian nhất định, dù chưa thấy drift. Đây là trigger quản trị để xem xét:

- Mô hình có còn phù hợp với quy trình hiện tại không?
- Dữ liệu huấn luyện có còn đại diện không?
- Dependency hoặc runtime có cần cập nhật không?
- Có lỗ hổng giám sát hoặc rủi ro mới không?

Tuổi mô hình là lý do để đánh giá, không phải bằng chứng rằng phải thay model.

## 5. Thiết kế baseline, cửa sổ và ngưỡng trigger

Trigger chỉ hữu ích khi biết đang so sánh với điều gì.

### 5.1. Baseline

Baseline có thể là:

- Tập dữ liệu train đã được phê duyệt.
- Một giai đoạn validation đại diện.
- Một cửa sổ production ổn định đã được kiểm tra.
- Metric của champion trên các cohort lịch sử tương ứng.

Không nên lấy một giai đoạn bất thường làm baseline. Với dữ liệu có mùa vụ, cần so sánh các giai đoạn tương đồng, chẳng hạn cùng ngày trong tuần hoặc cùng mùa.

### 5.2. Cửa sổ quan sát

Có thể dùng:

- Fixed window: từ ngày A đến ngày B.
- Rolling window: N ngày gần nhất.
- Cohort window: nhóm dự đoán có cùng thời điểm phát sinh.
- Event-count window: N sự kiện gần nhất.

Rolling window phản ứng nhanh nhưng có thể dao động mạnh khi support nhỏ. Cửa sổ dài ổn định hơn nhưng có thể che giấu thay đổi mới.

### 5.3. Ngưỡng cảnh báo không phải hằng số phổ quát

Một số detector như PSI, KS hoặc Jensen-Shannon divergence thường được dùng để đo thay đổi phân phối. Các ngưỡng như PSI 0,1 hoặc 0,25 đôi khi được dùng như quy ước thực hành, nhưng không phải ranh giới đúng/sai áp dụng cho mọi feature và mọi bài toán.

Với các bin i, PSI thường được tính:

\[
PSI=\sum_i (p_i-q_i)\ln\left(\frac{p_i}{q_i}\right),
\]

trong đó \(p_i\) là tỷ lệ của bin i trong baseline và \(q_i\) là tỷ lệ của bin i trong cửa sổ mới. Nếu một bin có tỷ lệ bằng 0, cần smoothing có kiểm soát trước khi lấy log.

Ngưỡng cần được hiệu chỉnh theo:

- Kích thước mẫu.
- Mức độ quan trọng của feature.
- Phân phối nền và tính mùa vụ.
- Chi phí của cảnh báo giả và bỏ sót.
- Tác động của thay đổi lên quyết định.

### 5.4. Dùng cả effect size và support

Với dữ liệu rất lớn, kiểm định thống kê có thể phát hiện khác biệt rất nhỏ nhưng không có ý nghĩa thực tế. Với dữ liệu nhỏ, khác biệt lớn có thể chưa đạt ý nghĩa thống kê.

Vì vậy nên xem đồng thời:

- Mức chênh lệch hoặc effect size.
- Số mẫu và số mẫu theo nhóm.
- Khoảng tin cậy hoặc độ bất định.
- Mức độ lặp lại qua nhiều cửa sổ.

### 5.5. Yêu cầu nhiều cửa sổ liên tiếp

Một spike trong một ngày có thể do chiến dịch, ngày lễ hoặc lỗi tạm thời. Có thể yêu cầu detector vượt ngưỡng trong K cửa sổ liên tiếp hoặc trong một tỷ lệ cửa sổ gần đây trước khi mở incident.

Quy tắc này giảm cảnh báo giả nhưng làm phản ứng chậm hơn. Với lỗi dữ liệu nghiêm trọng như sai schema hoặc đơn vị, không nên chờ nhiều cửa sổ; cần chặn dữ liệu hoặc chuyển sang fallback ngay.

## 6. Theo dõi những tín hiệu nào?

Một dashboard retraining nên tách ít nhất bốn lớp tín hiệu.

### 6.1. Data quality

- Missing rate.
- Invalid value rate.
- Schema mismatch.
- Duplicate rate.
- Feature freshness.
- Tỷ lệ dữ liệu đến muộn.
- Tỷ lệ bản ghi bị loại.

Data quality thường cần ngưỡng hard gate. Nếu feature quan trọng sai đơn vị hoặc schema, nên quarantine dữ liệu thay vì đưa vào training.

### 6.2. Data drift và prediction drift

Data drift đo thay đổi phân phối đầu vào. Prediction drift đo thay đổi phân phối score hoặc nhãn dự đoán.

Prediction drift có thể đến từ:

- Thay đổi population.
- Thay đổi threshold.
- Thay đổi model version.
- Thay đổi feature pipeline.
- Drift thật của hành vi.

Nó là tín hiệu cần điều tra, không phải bằng chứng độc lập về chất lượng.

### 6.3. Performance drift

Khi có nhãn, so sánh metric trên cohort mới với baseline hoặc champion:

\[
\Delta M=M_{\text{recent}}-M_{\text{baseline}}.
\]

Với metric càng cao càng tốt, \(\Delta M<0\) có thể biểu thị suy giảm. Với metric càng thấp càng tốt như MAE, cần đảo chiều diễn giải.

Để tránh nhầm lẫn, nên định nghĩa một degradation score theo chiều dương là xấu:

\[
D=
\begin{cases}
M_{\text{baseline}}-M_{\text{recent}}, & \text{metric cần maximize}\\
M_{\text{recent}}-M_{\text{baseline}}, & \text{metric cần minimize}.
\end{cases}
\]

Trigger có thể xảy ra khi D vượt ngưỡng đã xác định và support đủ lớn.

### 6.4. Fairness, calibration và business outcomes

Ngoài metric tổng thể, cần theo dõi:

- TPR/FPR hoặc metric phù hợp theo nhóm.
- Calibration theo nhóm nếu score được dùng như xác suất.
- Tỷ lệ override hoặc khiếu nại.
- Chi phí false positive và false negative.
- Business KPI có liên quan đến quyết định của mô hình.

Metric tổng thể ổn định không đảm bảo mọi nhóm đều ổn định. Cần giữ định nghĩa nhóm, support và quy tắc bảo vệ quyền riêng tư nhất quán.

## 7. Độ trễ nhãn và label maturity

Nhiều bài toán không biết kết quả thực tế ngay sau khi dự đoán.

Ví dụ:

- Churn chỉ được xác nhận sau 60 ngày không hoạt động.
- Khoản vay cần nhiều tháng mới biết có vỡ nợ.
- Giao dịch gian lận cần thời gian điều tra.
- Hàng hóa cần thời gian giao và thời hạn đổi trả.

### 7.1. Không đánh giá cohort chưa trưởng thành

Nếu nhãn cần 60 ngày để xác định, cohort dự đoán tuần trước chưa đủ dữ kiện. So sánh cohort đó với cohort lịch sử đã đủ 60 ngày sẽ làm metric hiện tại bị thiên lệch.

Nên định nghĩa:

- Prediction time: thời điểm mô hình tạo dự đoán.
- Label horizon: khoảng thời gian cần quan sát để xác định kết quả.
- Label available time: thời điểm nhãn thực sự có thể sử dụng.
- Maturity rule: điều kiện cohort được xem là đủ trưởng thành.

Chỉ tính performance trigger trên cohort đã đáp ứng maturity rule hoặc dùng phương pháp thống kê phù hợp với censoring/delayed feedback.

### 7.2. Nhãn đến muộn không đồng nghĩa nhãn âm

Không có nhãn tại thời điểm hiện tại không có nghĩa Y=0. Không được tự gán nhãn âm cho các trường hợp chưa đủ thời gian quan sát.

Nếu dùng proxy label, cần ghi rõ proxy đó đo điều gì, sai lệch ra sao và có quan hệ thế nào với target cuối cùng.

### 7.3. Cohort-based evaluation

Đánh giá theo cohort dự đoán giúp so sánh các nhóm có cùng thời gian trưởng thành. Ví dụ, so sánh các giao dịch được chấm điểm trong tháng 1 và tháng 2 sau khi cả hai cohort đã qua cùng thời hạn điều tra.

## 8. Vòng phản hồi dữ liệu (data feedback loop)

Một vòng phản hồi có thể mô tả như sau:

```text
Dữ liệu đầu vào
      |
      v
Model inference -----> Prediction log + feature snapshot
      |                              |
      v                              v
Quyết định nghiệp vụ              Nhãn / outcome đến sau
      |                              |
      v                              v
Tác động thực tế --------------> Label validation
                                     |
                                     v
                          Dataset theo thời điểm
                                     |
                                     v
                         Train + validation + backtest
                                     |
                                     v
                         Candidate evaluation
                                     |
                                     v
                       Canary / promote / rollback
                                     |
                                     v
                              Monitoring
                                     |
                                     +----> vòng tiếp theo
```

### 8.1. Prediction log cần lưu gì?

Để nối dự đoán với kết quả thực tế, cần lưu đủ metadata:

- Prediction ID hoặc request/event ID duy nhất.
- Entity ID được giả danh hóa nếu có thể.
- Prediction timestamp và event timestamp.
- Model version và artifact digest.
- Feature schema/version và preprocessing version.
- Feature snapshot hoặc tham chiếu bất biến tới snapshot.
- Score, predicted class và threshold/policy version.
- Quyết định downstream nếu có.
- Label, label source và label available time khi nhãn đến.

Không nên chỉ lưu score cuối cùng. Nếu không biết mô hình đã dùng feature nào, version nào và tại thời điểm nào, việc tái lập hoặc điều tra lỗi sẽ khó khăn.

### 8.2. Lưu feature snapshot hay tái tạo feature?

Có thể lưu feature snapshot trực tiếp hoặc lưu khóa/tham chiếu để tái tạo từ kho dữ liệu lịch sử.

- Snapshot giúp tái lập đúng đầu vào đã dùng nhưng tăng chi phí lưu trữ và yêu cầu quản trị dữ liệu.
- Tái tạo feature tiết kiệm lưu trữ nhưng đòi hỏi dữ liệu lịch sử bất biến, logic feature có version và point-in-time join chính xác.

Quyết định phụ thuộc yêu cầu audit, quyền riêng tư, thời hạn lưu và khả năng tái tạo.

### 8.3. Nối nhãn với dự đoán

Nối theo prediction ID hoặc khóa nghiệp vụ cùng thời điểm, không chỉ theo entity ID. Một khách hàng có thể có nhiều dự đoán ở nhiều thời điểm; gán một outcome cuối cùng cho mọi dự đoán có thể sai.

Với nhãn có horizon, cần xác định outcome thuộc prediction nào và cửa sổ nào. Cần xử lý nhiều dự đoán trùng lặp, event đến muộn và nhãn được sửa sau điều tra.

## 9. Feedback bias và selective labels

Vòng phản hồi có thể tạo thiên lệch nếu dữ liệu mới được quan sát phụ thuộc vào quyết định của mô hình cũ.

### 9.1. Selective labels

Giả sử hệ thống xét duyệt chỉ cho vay những hồ sơ được mô hình cũ chấp thuận. Với hồ sơ bị từ chối, ta không quan sát được liệu họ có trả nợ đúng hạn nếu được vay hay không.

Nếu lấy dữ liệu đã quan sát để retrain mà coi hồ sơ bị từ chối là người không trả nợ, mô hình sẽ học một nhãn không tồn tại.

Đây là selective labels: kết quả chỉ được quan sát ở một phần population do chính sách quyết định trước đó lựa chọn.

### 9.2. Feedback loop tự củng cố

Ví dụ, hệ thống chỉ hiển thị nội dung mà mô hình dự đoán người dùng thích. Hành vi tương tác sau đó chủ yếu đến từ nội dung đã được hiển thị. Dữ liệu mới phản ánh một phần lựa chọn của hệ thống, khiến mô hình tiếp tục ưu tiên cùng loại nội dung.

Dữ liệu feedback không còn là quan sát độc lập của sở thích ban đầu.

### 9.3. Intervention changes outcomes

Mô hình có thể kích hoạt hành động làm thay đổi chính kết quả cần dự đoán:

- Cảnh báo giúp nhân viên can thiệp và ngăn sự cố.
- Gửi ưu đãi khiến khách hàng không rời bỏ.
- Tăng kiểm tra khiến nhiều trường hợp được phát hiện hơn.

Nếu chỉ nhìn outcome sau can thiệp, mô hình có thể bị đánh giá sai. Cần lưu cả prediction, action/policy đã áp dụng và outcome sau đó.

### 9.4. Biện pháp giảm feedback bias

- Lưu chính sách và xác suất lựa chọn (propensity) nếu hệ thống có randomization.
- Thiết kế exploration có kiểm soát và chỉ dùng khi an toàn, hợp lệ.
- Audit một mẫu các trường hợp không được chọn khi có thể thu thập nhãn đáng tin cậy.
- Dùng phương pháp đánh giá off-policy phù hợp khi có propensity và giả định cần thiết.
- Phân biệt outcome quan sát được với outcome phản thực chưa quan sát.
- Không tự gán nhãn từ predicted class của mô hình cũ.

Exploration không phải lúc nào cũng phù hợp, đặc biệt trong quyết định có rủi ro cao. Cần có giới hạn, giám sát con người và phê duyệt nghiệp vụ.

## 10. Chất lượng nhãn trước khi retrain

Dữ liệu mới chỉ có giá trị nếu nhãn đủ tin cậy.

Kiểm tra:

- Định nghĩa target có còn đúng không?
- Nhãn đến từ hệ thống nguồn nào?
- Có thay đổi guideline hoặc người gán nhãn không?
- Có tỷ lệ nhãn thiếu hoặc nhãn bị sửa bất thường không?
- Các nhóm có quy trình quan sát kết quả khác nhau không?
- Nhãn có bị ảnh hưởng bởi quyết định của model trước không?

Với nhãn do con người gán, có thể dùng double annotation hoặc adjudication cho một mẫu kiểm tra. Với nhãn tự động từ hệ thống nghiệp vụ, cần kiểm tra logic sinh nhãn và phiên bản quy tắc.

Không đưa predicted labels của champion vào tập ground truth chỉ để tăng số lượng dữ liệu. Pseudo-labeling là một phương pháp riêng, cần confidence threshold, kiểm soát lỗi tích lũy và đánh giá độc lập.

## 11. Xây dựng dataset retraining đúng thời điểm

### 11.1. Point-in-time correctness

Với một prediction tại thời điểm t, feature huấn luyện phải chỉ dùng thông tin có thể biết tại hoặc trước t. Không lấy giá trị feature hiện tại để thay cho giá trị lịch sử nếu feature đó đã thay đổi sau t.

### 11.2. Tránh leakage từ label horizon

Nếu target là churn trong 60 ngày sau prediction time, chỉ có thể xác nhận nhãn sau khi đủ 60 ngày và nguồn dữ liệu đã hoàn tất. Không dùng sự kiện xảy ra sau prediction time làm feature cho chính dự đoán đó.

### 11.3. Chia train, validation và test theo thời gian

Với dữ liệu production có thứ tự thời gian:

- Train dùng giai đoạn cũ hơn.
- Validation dùng giai đoạn sau train để chọn cấu hình và threshold.
- Test dùng giai đoạn mới hơn, chưa tham gia lựa chọn.

Không xáo trộn ngẫu nhiên toàn bộ dữ liệu nếu mục tiêu là mô phỏng dự đoán tương lai và có nguy cơ để dữ liệu tương lai lọt vào train.

### 11.4. Giữ baseline và dữ liệu lịch sử

Không nhất thiết chỉ dùng dữ liệu mới nhất. Có thể kết hợp dữ liệu lịch sử và dữ liệu gần đây để giữ khả năng tổng quát hóa qua các mùa hoặc nhóm hiếm.

Một số chiến lược:

- Sliding window: chỉ dùng N tháng gần nhất.
- Expanding window: giữ toàn bộ lịch sử đã được phê duyệt.
- Time decay weighting: giảm trọng số dữ liệu cũ.
- Balanced sampling: kiểm soát support nhóm/lớp.

Chọn chiến lược bằng backtesting trên nhiều mốc thời gian, không chỉ một lần chia.

Nếu nhãn được xác định trong một horizon kéo dài qua ranh giới train/validation/test, các cửa sổ outcome có thể chồng lấn. Cần cân nhắc purge hoặc embargo quanh ranh giới để tránh một phần thông tin của cùng outcome xuất hiện ở nhiều split. Nếu một entity xuất hiện nhiều lần, quyết định giữ entity ở nhiều giai đoạn hay tách group phải mô phỏng đúng mục tiêu triển khai: dự đoán tương lai cho khách hàng hiện hữu hay tổng quát hóa sang entity chưa từng thấy.

## 12. Quy trình retraining có kiểm soát

Một quy trình thực tế:

1. **Monitor:** thu thập data quality, drift, performance, fairness và business metrics.
2. **Trigger:** phát alert hoặc mở retraining run theo chính sách.
3. **Triage:** xác định nguyên nhân là drift, lỗi pipeline, thay đổi target hay nhãn chưa trưởng thành.
4. **Prepare:** tạo snapshot, xác minh nhãn, point-in-time join và kiểm tra data contract.
5. **Train:** chạy pipeline huấn luyện có version và cấu hình tái lập.
6. **Validate:** so sánh với champion trên các time split và slice đã định.
7. **Review:** kiểm tra metric, calibration, fairness, latency, chi phí và rủi ro.
8. **Release:** shadow hoặc canary trước khi promote.
9. **Monitor:** theo dõi sau phát hành và giữ khả năng rollback.

### 12.1. Champion và challenger

Champion là model hiện đang phục vụ production. Challenger là model candidate được huấn luyện hoặc cấu hình mới.

Challenger chỉ nên thay champion khi đạt các điều kiện đã định trước, chẳng hạn:

- Metric chính không kém hơn giới hạn cho phép.
- Metric quan trọng theo nhóm không suy giảm quá ngưỡng.
- Calibration đạt yêu cầu nếu dùng xác suất.
- Latency, throughput và memory đáp ứng SLA.
- Data schema và feature definitions tương thích.
- Không có lỗi nghiêm trọng trong shadow/canary.

Không nên chỉ promote vì challenger có một điểm metric cao hơn trên một tập validation.

### 12.2. Backtesting nhiều mốc thời gian

Thay vì đánh giá một giai đoạn duy nhất, có thể chạy nhiều origin:

- Train đến tháng 1, validate tháng 2.
- Train đến tháng 2, validate tháng 3.
- Train đến tháng 3, validate tháng 4.

Quan sát độ ổn định của metric, nhóm yếu và lựa chọn hyperparameter. Cách này giúp phát hiện candidate chỉ thắng ở một giai đoạn thuận lợi.

### 12.3. Promotion gate

Một promotion gate có thể gồm:

- Data validation pass.
- Minimum sample support pass.
- Metric quality pass.
- Fairness/slice constraints pass.
- Calibration pass nếu cần.
- Operational load test pass.
- Security and dependency checks pass.
- Owner approval pass.

Nếu một điều kiện hard gate không đạt, candidate không được promote dù metric tổng thể cao.

### 12.4. Rollback

Giữ artifact champion trước đó, model metadata, feature schema tương thích và cấu hình threshold. Khi phát hiện sự cố:

1. Chặn rollout hoặc chuyển traffic về champion trước.
2. Khôi phục policy và model version tương thích.
3. Kiểm tra feature pipeline và state nếu có.
4. Ghi lại thời điểm, phạm vi và nguyên nhân rollback.
5. Tạo incident để xác định liệu cần sửa dữ liệu, code hay mô hình.

## 13. Ví dụ Python: đo Population Stability Index

PSI có thể dùng để so sánh phân phối của một feature giữa baseline và dữ liệu mới. Ví dụ dưới đây tạo các bin từ baseline, sau đó tính tỷ trọng mỗi bin trong hai tập.

```python
import numpy as np
import pandas as pd


def population_stability_index(
    reference,
    current,
    n_bins=10,
    epsilon=1e-6,
):
    reference = np.asarray(reference, dtype=float)
    current = np.asarray(current, dtype=float)

    reference_valid = np.isfinite(reference)
    current_valid = np.isfinite(current)
    reference_nonfinite = int((~reference_valid).sum())
    current_nonfinite = int((~current_valid).sum())
    reference = reference[reference_valid]
    current = current[current_valid]

    if len(reference) == 0 or len(current) == 0:
        raise ValueError("Both samples must contain finite values.")
    if n_bins < 2:
        raise ValueError("n_bins must be at least 2.")
    if epsilon <= 0:
        raise ValueError("epsilon must be positive.")

    quantiles = np.linspace(0, 1, n_bins + 1)
    inner_edges = np.unique(
        np.quantile(reference, quantiles[1:-1])
    )

    # Infinite endpoints ensure values outside reference range
    # are counted rather than silently dropped.
    edges = np.concatenate(([-np.inf], inner_edges, [np.inf]))
    if len(edges) < 3:
        # Constant reference: one central interval plus tails.
        center = float(reference[0])
        edges = np.array([-np.inf, center, np.inf])

    ref_counts, _ = np.histogram(reference, bins=edges)
    cur_counts, _ = np.histogram(current, bins=edges)

    # Add a small pseudocount and renormalize each distribution.
    ref_pct = (ref_counts + epsilon) / (
        ref_counts.sum() + epsilon * len(ref_counts)
    )
    cur_pct = (cur_counts + epsilon) / (
        cur_counts.sum() + epsilon * len(cur_counts)
    )

    psi = np.sum(
        (cur_pct - ref_pct) * np.log(cur_pct / ref_pct)
    )

    table = pd.DataFrame({
        "reference_share": ref_pct,
        "current_share": cur_pct,
        "bin_left": edges[:-1],
        "bin_right": edges[1:],
    })

    invalid_counts = {
        "reference_nonfinite": reference_nonfinite,
        "current_nonfinite": current_nonfinite,
    }
    return float(psi), table, invalid_counts


rng = np.random.default_rng(42)
reference_feature = rng.normal(0, 1, 10_000)
current_feature = rng.normal(0.25, 1.1, 5_000)

psi_value, bin_report, invalid_counts = population_stability_index(
    reference_feature,
    current_feature,
    n_bins=10,
)

print("PSI:", psi_value)
print(bin_report)
print("Non-finite values excluded:", invalid_counts)
```

PSI đo thay đổi phân phối biên của một feature, không đo trực tiếp suy giảm chất lượng dự đoán. Hàm ví dụ loại giá trị không hữu hạn khỏi phép tính và trả số lượng đã loại; cần giám sát missing/invalid rate riêng vì tỷ lệ này có thể là tín hiệu data quality quan trọng. Với feature phân loại, có thể tính tỷ lệ từng category và dùng một cách đo khoảng cách phân phối phù hợp. Nếu baseline có category mới hoặc category hiếm, cần xử lý smoothing và nhóm unknown có chủ đích.

Không áp dụng một ngưỡng PSI cố định cho mọi feature. Hãy hiệu chỉnh theo baseline, support, mức thay đổi thực tế và tác động của feature lên dự đoán.

## 14. Ví dụ Python: quyết định mở retraining run

Ví dụ sau tách data-quality gate, performance trigger và persistent drift. Khi drift tăng nhưng chưa có nhãn, hệ thống chỉ yêu cầu điều tra; không tự động kết luận phải huấn luyện lại.

```python
def decide_retraining_action(
    data_quality_pass,
    scheduled_due,
    drift_history,
    drift_threshold,
    quality_baseline=None,
    quality_recent=None,
    quality_drop_limit=None,
    quality_metric_higher_is_better=True,
    labeled_support=0,
    minimum_labeled_support=500,
    consecutive_windows=2,
):
    if consecutive_windows < 1:
        raise ValueError("consecutive_windows must be at least 1.")
    if labeled_support < 0 or minimum_labeled_support < 1:
        raise ValueError("Labeled support values must be valid non-negative counts.")

    if not data_quality_pass:
        return {
            "action": "quarantine_or_fix_data",
            "reasons": ["data_quality_gate_failed"],
        }

    reasons = []

    if scheduled_due:
        reasons.append("scheduled_review_due")

    persistent_drift = (
        len(drift_history) >= consecutive_windows
        and all(
            value > drift_threshold
            for value in drift_history[-consecutive_windows:]
        )
    )

    if persistent_drift:
        reasons.append("persistent_feature_drift")

    performance_breach = False
    if (
        quality_baseline is not None
        and quality_recent is not None
        and quality_drop_limit is not None
        and labeled_support >= minimum_labeled_support
    ):
        if quality_metric_higher_is_better:
            degradation = quality_baseline - quality_recent
        else:
            degradation = quality_recent - quality_baseline
        performance_breach = degradation > quality_drop_limit
        if performance_breach:
            reasons.append("validated_performance_degradation")

    if performance_breach or scheduled_due:
        action = "train_candidate"
    elif persistent_drift:
        action = "investigate_drift_and_labels"
    else:
        action = "continue_monitoring"

    if (
        quality_recent is not None
        and labeled_support < minimum_labeled_support
    ):
        reasons.append("insufficient_mature_labels")

    return {
        "action": action,
        "reasons": reasons,
        "persistent_drift": persistent_drift,
        "performance_breach": performance_breach,
    }


decision = decide_retraining_action(
    data_quality_pass=True,
    scheduled_due=False,
    drift_history=[0.08, 0.14, 0.18],
    drift_threshold=0.12,
    quality_baseline=0.91,
    quality_recent=0.84,
    quality_drop_limit=0.04,
    quality_metric_higher_is_better=True,
    labeled_support=1200,
    minimum_labeled_support=500,
)

print(decision)
```

Hàm này là ví dụ chính sách đơn giản. Tham số quality_metric_higher_is_better phải được đặt đúng với metric: True cho recall/F1/AUC, False cho MAE/RMSE/loss. Trong hệ thống thật, quality_baseline và quality_recent phải cùng định nghĩa metric, threshold, cohort maturity và cách lấy mẫu. Cần bổ sung confidence interval, phân tích theo nhóm, seasonal baseline và cơ chế xác nhận trước khi mở run.

## 15. Ví dụ Python: chia dữ liệu theo thời gian và độ trưởng thành của nhãn

Đoạn code minh họa cách chỉ đưa các nhãn đã có sẵn trước thời điểm huấn luyện vào tập train. Dữ liệu validation và test được chia theo prediction time để mô phỏng tương lai.

```python
import pandas as pd

# Giả sử bảng có:
# prediction_time, label_available_at, label, feature_1, feature_2
data = pd.read_parquet("data/point_in_time_training_table.parquet")

data["prediction_time"] = pd.to_datetime(
    data["prediction_time"],
    utc=True,
)
data["label_available_at"] = pd.to_datetime(
    data["label_available_at"],
    utc=True,
)
data = data.loc[
    data["label_available_at"].notna() & data["label"].notna()
].copy()

train_cutoff = pd.Timestamp("2026-06-01", tz="UTC")
validation_cutoff = pd.Timestamp("2026-08-01", tz="UTC")
test_cutoff = pd.Timestamp("2026-10-01", tz="UTC")
evaluation_as_of = pd.Timestamp("2026-12-15", tz="UTC")

train = data.loc[
    (data["prediction_time"] < train_cutoff)
    & (data["label_available_at"] <= train_cutoff)
].copy()

validation = data.loc[
    (data["prediction_time"] >= train_cutoff)
    & (data["prediction_time"] < validation_cutoff)
    & (data["label_available_at"] <= evaluation_as_of)
].copy()

test = data.loc[
    (data["prediction_time"] >= validation_cutoff)
    & (data["prediction_time"] < test_cutoff)
    & (data["label_available_at"] <= evaluation_as_of)
].copy()

feature_columns = ["feature_1", "feature_2"]

if train.empty or validation.empty or test.empty:
    raise ValueError("A time split is empty; review cutoffs and label maturity.")

X_train, y_train = train[feature_columns], train["label"]
X_validation, y_validation = (
    validation[feature_columns],
    validation["label"],
)
X_test, y_test = test[feature_columns], test["label"]

print({
    "train_rows": len(train),
    "validation_rows": len(validation),
    "test_rows": len(test),
    "train_max_prediction_time": train["prediction_time"].max(),
    "validation_min_prediction_time": validation["prediction_time"].min(),
    "test_min_prediction_time": test["prediction_time"].min(),
})
```

Đây chỉ là ví dụ chia mốc thời gian. Dòng lọc loại bản ghi chưa có label_available_at hoặc label khỏi tập đánh giá; trạng thái pending không được đổi thành nhãn âm. Tập validation/test phải được chọn sao cho nhãn đã trưởng thành tại thời điểm đánh giá thực tế; trong ví dụ, evaluation_as_of là mốc dữ liệu được phép sử dụng. Nếu label horizon dài hơn, cần lùi cutoff hoặc loại cohort chưa trưởng thành. Các feature trong bảng phải được tạo bằng point-in-time join; đoạn code không tự sửa leakage nếu bảng nguồn đã chứa feature tương lai. Trong quy trình thực tế, nên kiểm tra thêm label_status để chỉ giữ nhãn final/đã được xác nhận, nếu nguồn dữ liệu có trạng thái này.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Retrain theo lịch quá dày | Tốn compute và tăng rủi ro phát hành | Dùng lịch như checkpoint đánh giá, không auto-promote |
| Retrain ngay khi PSI tăng | Học theo thay đổi không ảnh hưởng chất lượng | Xác minh drift, nhãn và performance |
| Bỏ qua data quality gate | Candidate học từ lỗi pipeline | Quarantine và sửa dữ liệu trước |
| So sánh cohort chưa đủ nhãn | Performance hiện tại bị đánh giá sai | Dùng label maturity và cohort tương đương |
| Coi nhãn chưa đến là nhãn âm | Tạo nhãn sai có hệ thống | Giữ trạng thái pending/unknown |
| Dùng predicted label làm ground truth | Vòng lặp tự củng cố sai lầm | Thu thập outcome độc lập hoặc pseudo-label có kiểm soát |
| Chỉ học từ trường hợp model cũ chọn | Selective-label bias | Audit trường hợp không được chọn và lưu policy |
| Không lưu prediction-time feature | Không tái lập được dự đoán | Lưu snapshot hoặc tham chiếu bất biến có version |
| Random split dữ liệu theo thời gian | Leakage từ tương lai | Dùng chronological split/backtesting |
| Chỉ dùng dữ liệu mới nhất | Quên mùa vụ hoặc nhóm hiếm | So sánh sliding/expanding window và weighting |
| Chọn candidate theo một metric tổng thể | Nhóm yếu hoặc chi phí vận hành bị che khuất | Dùng promotion gate nhiều tiêu chí |
| Không có champion rollback | Sự cố candidate khó khôi phục | Giữ artifact, metadata và quy trình rollback |
| Coi business KPI giảm là lỗi model | Sửa sai thành phần | Phân tích nguyên nhân ngoài model |
| Không giám sát sau retrain | Không biết model mới có suy giảm | Theo dõi cohort, drift và performance sau phát hành |

## 17. Checklist chính sách retraining

Một chính sách có thể được mô tả bằng các mục sau:

| Thành phần | Câu hỏi cần chốt |
| --- | --- |
| Mục tiêu | Model phục vụ quyết định nào và lỗi nào gây hại? |
| Lịch đánh giá | Bao lâu xem xét một lần? |
| Trigger dữ liệu | Feature nào được theo dõi và baseline nào được dùng? |
| Trigger hiệu năng | Metric, threshold, support và cohort maturity là gì? |
| Trigger nghiệp vụ | KPI nào liên quan trực tiếp đến quyết định của model? |
| Data gate | Điều kiện schema, missing, duplicate và freshness? |
| Label policy | Nguồn nhãn, độ trễ, maturity và quy trình sửa nhãn? |
| Dataset policy | Point-in-time join, time split, retention và sampling? |
| Candidate gate | Metric tổng thể, slice, fairness, calibration và SLA? |
| Release | Shadow, canary, approval và rollback? |
| Ownership | Ai nhận alert, duyệt retraining và chịu trách nhiệm vận hành? |
| Audit | Lưu run ID, dataset version, model version và quyết định? |

## 18. Bài tập thực hành và tự đối chiếu

### Bài 1 — Phân biệt drift

Một ứng dụng nhận thấy:

- Tỷ lệ khách hàng mới tăng.
- Tỷ lệ churn thực tế tăng sau khi nhãn trưởng thành.
- Cùng một feature usage trước đây gắn với churn thấp, nay gắn với churn cao.

Phân loại tín hiệu nào có thể là covariate shift, label shift và concept drift. Giải thích vì sao cần kiểm tra thêm trước khi kết luận.

### Bài 2 — Chọn trigger

Một mô hình có:

- PSI feature chính vượt ngưỡng trong một cửa sổ.
- Accuracy chưa có vì nhãn chưa trưởng thành.
- Missing rate tăng nhẹ nhưng vẫn trong data contract.

Nên thực hiện hành động nào? Có nên tự động retrain ngay không?

### Bài 3 — Tính degradation

Metric recall cần maximize:

- Baseline = 0,92.
- Recent = 0,84.
- Ngưỡng degradation = 0,05.

1. Tính degradation.
2. Trigger performance có vượt ngưỡng không?
3. Cần thêm điều kiện nào trước khi mở retraining run?

### Bài 4 — Label maturity

Một mô hình dự đoán default trong 90 ngày sau giải ngân. Một cohort mới chỉ được quan sát 30 ngày.

1. Vì sao không thể tính default rate cuối cùng như cohort đã đủ 90 ngày?
2. Cần lưu các timestamp nào?
3. Có thể làm gì trong thời gian chờ nhãn?

### Bài 5 — Selective labels

Một hệ thống chỉ quan sát kết quả trả nợ của hồ sơ được duyệt. Hồ sơ bị từ chối không có outcome.

1. Vì sao retrain trên dữ liệu quan sát có thể thiên lệch?
2. Có thể lưu thêm metadata gì?
3. Nêu một cách thu thập bằng chứng bổ sung có kiểm soát.

### Bài 6 — Thiết kế vòng retraining

Thiết kế chính sách retraining cho mô hình phát hiện gian lận:

1. Chọn data-quality signals và drift signals.
2. Xác định label maturity.
3. Chọn metric hiệu năng và metric theo nhóm.
4. Đề xuất trigger mở candidate.
5. Đề xuất time split/backtesting.
6. Xác định promotion gate và rollback.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Tỷ lệ khách hàng mới tăng có thể là covariate shift nếu phân phối X đổi. Churn prevalence tăng có thể là label shift nếu P(Y) đổi. Cùng usage nhưng quan hệ với churn đổi là dấu hiệu concept drift. Cần nhãn đã trưởng thành, kiểm tra chất lượng nhãn, mùa vụ và thay đổi chính sách trước khi kết luận.

**Bài 2.** Nên phát alert và điều tra feature drift, kiểm tra nguồn dữ liệu, support, mùa vụ và feature quan trọng. Chưa có nhãn nên chưa thể kết luận performance giảm. Không tự động promote candidate chỉ từ một cửa sổ PSI; có thể tạo candidate để thử nghiệm nếu lịch hoặc chính sách yêu cầu, nhưng cần đánh giá độc lập.

**Bài 3.** Degradation = 0,92−0,84=0,08. Giá trị này lớn hơn 0,05 nên vượt ngưỡng. Trước khi retrain cần xác nhận cohort đã trưởng thành, support đủ, định nghĩa recall/threshold nhất quán, nhãn đáng tin cậy và không có lỗi pipeline.

**Bài 4.** Cohort mới chưa đủ thời gian để biết default trong 90 ngày; coi các trường hợp chưa default sau 30 ngày là negative sẽ tạo nhãn sai. Cần prediction_time, disbursement_time, label horizon, label_available_at và trạng thái pending/final. Có thể giám sát data quality, score drift và vận hành; dùng proxy chỉ khi được xác thực và ghi rõ giới hạn.

**Bài 5.** Outcome chỉ quan sát ở nhóm được duyệt nên dữ liệu thiếu kết quả phản thực của nhóm bị từ chối. Cần lưu prediction, score, threshold, decision, policy version, propensity nếu có randomization và nguồn outcome. Có thể audit một mẫu có kiểm soát hoặc dùng thiết kế exploration hợp lệ dưới giám sát.

**Bài 6.** Câu trả lời tốt cần kết hợp data contract, feature drift, label maturity theo thời gian điều tra gian lận, precision/recall hoặc cost-weighted loss, metric theo nhóm, backtesting theo thời gian, candidate gate, canary và rollback. Không dùng drift đơn lẻ làm bằng chứng chắc chắn rằng model đã suy giảm.

</details>

## Tổng kết

- Retraining là tạo candidate mới từ dữ liệu cập nhật; trigger không đồng nghĩa tự động promote.
- Covariate shift, label shift, concept drift và data quality failure là các hiện tượng khác nhau.
- Có thể mở quy trình đánh giá theo lịch, drift, performance hoặc business KPI, nhưng cần ngưỡng và support phù hợp.
- Drift là tín hiệu điều tra; hiệu năng cần nhãn đủ trưởng thành để xác nhận.
- Không gán nhãn âm cho kết quả chưa quan sát và không dùng predicted label của model cũ làm ground truth.
- Feedback loop cần nối prediction, feature snapshot, model version, quyết định và outcome bằng khóa cùng thời điểm.
- Selective labels và intervention có thể làm dữ liệu feedback thiên lệch hoặc tự củng cố chính sách cũ.
- Dataset retraining phải tuân thủ point-in-time correctness, label maturity và time-based evaluation.
- Candidate cần vượt qua champion comparison, slice/fairness checks, operational gate và rollout có kiểm soát.
- Monitoring tiếp tục sau phát hành; giữ khả năng rollback và lưu metadata để kiểm toán.

Huấn luyện lại có trách nhiệm là một quy trình dựa trên bằng chứng. Hệ thống cần biết dữ liệu đã thay đổi ra sao, nhãn nào đã đủ tin cậy, hiệu năng có thực sự suy giảm hay không và candidate mới có vượt qua các điều kiện triển khai hay không. Vòng phản hồi tốt giúp mô hình thích nghi mà vẫn giữ được khả năng tái lập, kiểm soát rủi ro và giải thích quyết định.
