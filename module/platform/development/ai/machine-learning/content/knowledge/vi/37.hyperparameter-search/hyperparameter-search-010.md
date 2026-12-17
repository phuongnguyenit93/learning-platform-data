# Chọn cấu hình theo nhiều mục tiêu chất lượng, tốc độ và độ ổn định

## Mục tiêu học tập

Khi tìm siêu tham số, cấu hình có điểm chất lượng cao nhất chưa chắc là lựa chọn phù hợp để triển khai. Một mô hình có F1 cao hơn một chút có thể cần thời gian suy luận gấp nhiều lần; một cấu hình rất nhanh có thể biến động mạnh giữa các lần chia dữ liệu hoặc random seed. Vì vậy, lựa chọn cấu hình thường là bài toán tối ưu nhiều mục tiêu (multi-objective optimization).

Sau bài học, bạn có thể:

1. Xác định các mục tiêu chất lượng, tốc độ và độ ổn định cho một bài toán cụ thể.
2. Phân biệt mục tiêu cần tối đa hóa, mục tiêu cần tối thiểu hóa và ràng buộc bắt buộc.
3. Đo chất lượng bằng metric phù hợp và đo tốc độ bằng thời gian huấn luyện, độ trễ suy luận, throughput hoặc tài nguyên.
4. Đánh giá độ ổn định qua nhiều fold, lần lặp và random seed.
5. Hiểu Pareto dominance và Pareto frontier để loại các cấu hình bị trội.
6. Chọn cấu hình từ Pareto frontier bằng ràng buộc, trọng số, thứ tự ưu tiên hoặc ngưỡng chấp nhận.
7. Tránh so sánh các cấu hình trên những split, phần cứng hoặc điều kiện benchmark không tương đương.
8. Dùng repeated cross-validation và benchmark suy luận để tạo bảng so sánh nhiều mục tiêu.
9. Phân biệt độ lệch giữa các fold với confidence interval và với độ ổn định của lựa chọn siêu tham số.
10. Chốt cấu hình bằng validation, giữ test độc lập cho đánh giá cuối.

Bài thuộc chương **Tìm siêu tham số** trong module **AI_MACHINE_LEARNING**. Tìm siêu tham số không chỉ là tìm một điểm số tốt nhất; mục tiêu là chọn cấu hình đáp ứng yêu cầu của bài toán, tài nguyên triển khai và mức độ tin cậy cần thiết.

## 1. Vì sao cần tối ưu nhiều mục tiêu?

Giả sử có ba cấu hình:

| Cấu hình | Macro F1 | Thời gian fit | Độ trễ suy luận p95 | Độ lệch F1 giữa các fold |
| --- | ---: | ---: | ---: | ---: |
| A | 0,93 | 18 phút | 42 ms | 0,018 |
| B | 0,92 | 4 phút | 8 ms | 0,009 |
| C | 0,94 | 35 phút | 95 ms | 0,035 |

Cấu hình C có F1 cao nhất, nhưng chậm nhất và kém ổn định nhất. Cấu hình B có F1 thấp hơn một chút nhưng nhanh hơn đáng kể và biến động ít hơn.

Không thể kết luận C luôn tốt hơn B chỉ vì F1 cao hơn. Nếu hệ thống cần phản hồi trong 20 ms, C không đáp ứng yêu cầu. Nếu mô hình được dùng trong quy trình rủi ro cao, độ ổn định có thể quan trọng hơn chênh lệch F1 rất nhỏ.

Một cấu hình được đánh giá theo vector mục tiêu:

\[
f(c)=
\left(
Q(c),\ -L(c),\ -V(c)
\right),
\]

trong đó:

- \(c\): cấu hình mô hình và siêu tham số.
- \(Q(c)\): chất lượng dự đoán, càng lớn càng tốt.
- \(L(c)\): chi phí tốc độ hoặc tài nguyên, càng nhỏ càng tốt.
- \(V(c)\): mức biến động hoặc độ thiếu ổn định, càng nhỏ càng tốt.

Ta cần lựa chọn cấu hình cân bằng các mục tiêu theo yêu cầu thực tế.

### 1.1. Tối ưu một mục tiêu và tối ưu nhiều mục tiêu

Tối ưu một mục tiêu thường có dạng:

\[
c^\star=\arg\max_c Q(c).
\]

Tối ưu nhiều mục tiêu không nhất thiết có một nghiệm duy nhất:

\[
\max_c \left(Q(c),-L(c),-V(c)\right).
\]

Một cấu hình có thể tốt hơn về chất lượng nhưng kém hơn về tốc độ. Khi các mục tiêu xung đột, thuật toán tìm kiếm thường trả về một tập cấu hình đánh đổi (trade-off), còn người thiết kế hệ thống quyết định cấu hình cuối theo yêu cầu nghiệp vụ.

## 2. Xác định mục tiêu chất lượng

Chất lượng phải được đo bằng metric phản ánh đúng loại lỗi mà ứng dụng quan tâm.

### 2.1. Phân loại

Có thể dùng:

- Accuracy khi các lớp và chi phí sai lầm tương đối cân bằng.
- Macro F1 khi cần quan tâm các lớp ngang nhau.
- Recall của lớp quan trọng khi bỏ sót lớp đó gây hậu quả lớn.
- Precision khi cảnh báo sai gây tốn kém.
- ROC-AUC hoặc PR-AUC khi đánh giá khả năng xếp hạng.
- Log loss hoặc Brier score khi chất lượng xác suất dự đoán quan trọng.

Không nên dùng một metric tổng hợp nếu nó che khuất lỗi quan trọng của lớp hiếm. Có thể giữ nhiều metric chất lượng làm mục tiêu hoặc đặt một metric làm mục tiêu chính, các metric còn lại thành điều kiện tối thiểu.

### 2.2. Hồi quy

Các metric thường gặp:

- MAE: sai số tuyệt đối trung bình, càng thấp càng tốt.
- RMSE: phạt mạnh sai số lớn, càng thấp càng tốt.
- \(R^2\): mức độ giải thích biến thiên theo định nghĩa của metric, thường càng cao càng tốt.
- Pinball loss: phù hợp với dự báo phân vị.

Nếu sai số lớn có chi phí cao, RMSE có thể phù hợp hơn MAE. Nếu cần dự báo ổn định trước ngoại lệ, MAE có thể dễ diễn giải hơn. Metric phải theo chi phí của ứng dụng, không chỉ theo thói quen.

### 2.3. Chất lượng xác suất và hiệu chỉnh

Một mô hình có thể xếp hạng tốt nhưng xác suất dự đoán không được hiệu chỉnh. Nếu xác suất được dùng để quyết định ngưỡng, phân bổ nguồn lực hoặc tính rủi ro, hãy theo dõi thêm:

- Log loss.
- Brier score.
- Calibration error hoặc reliability diagram.

Chất lượng dự đoán và chất lượng xác suất có thể tạo thành hai mục tiêu riêng.

### 2.4. Ngưỡng dự đoán là một phần cấu hình

Trong phân loại nhị phân, threshold quyết định cách chuyển score thành nhãn. Threshold ảnh hưởng precision, recall, F1 và số cảnh báo.

Nếu threshold được tối ưu, phải chọn nó trên validation hoặc trong inner cross-validation. Không được chọn threshold trên test rồi báo metric test như một đánh giá độc lập.

## 3. Xác định mục tiêu tốc độ và tài nguyên

Nhanh có thể có nhiều nghĩa. Cần đo đúng giai đoạn của vòng đời mô hình.

### 3.1. Thời gian huấn luyện

Fit time đo thời gian huấn luyện mô hình trên một tập dữ liệu và phần cứng xác định. Nó quan trọng khi:

- Mô hình phải huấn luyện lại thường xuyên.
- Dữ liệu tăng nhanh.
- Có ngân sách compute giới hạn.
- Hyperparameter search phải chạy nhiều cấu hình.

Cần phân biệt thời gian fit một lần với tổng chi phí tìm kiếm. Một cấu hình fit 1 phút nhưng cần 500 lần thử có thể tốn hơn cấu hình fit 5 phút nhưng chỉ cần 20 lần thử.

### 3.2. Độ trễ suy luận (inference latency)

Latency là thời gian xử lý yêu cầu. Cần đo trong điều kiện gần với triển khai:

- Batch size 1 hay batch lớn.
- CPU hay GPU.
- Có warm-up hay cold start.
- Số luồng và mức concurrency.
- Preprocessing có nằm trong phép đo hay không.

Không nên dùng mean_score_time của cross-validation như độ trễ production. Thời gian đó đo việc chấm điểm trên batch validation trong môi trường CV, không nhất thiết phản ánh request latency thực tế.

### 3.3. Throughput

Throughput là số mẫu hoặc yêu cầu xử lý trong một đơn vị thời gian:

\[
\operatorname{Throughput}=
\frac{\text{số mẫu xử lý}}{\text{thời gian}}.
\]

Latency và throughput liên quan nhưng không đồng nghĩa. Một hệ thống batch có thể có throughput cao dù latency cho từng request không thấp.

### 3.4. Tài nguyên

Các mục tiêu triển khai có thể gồm:

- Peak memory hoặc RAM/GPU memory.
- Kích thước mô hình trên đĩa.
- CPU/GPU utilization.
- Năng lượng hoặc chi phí cloud.
- Thời gian khởi động và tải mô hình.

Nếu một cấu hình vượt giới hạn RAM hoặc latency SLA, đó có thể là ràng buộc loại trừ thay vì một mục tiêu để đánh đổi.

### 3.5. Đo tốc độ công bằng

Để so sánh cấu hình:

1. Dùng cùng phần cứng và phần mềm nếu có thể.
2. Cố định batch size, số luồng và kiểu dữ liệu đầu vào.
3. Warm-up trước khi đo nếu hệ thống production cũng warm-up.
4. Đo nhiều lần và báo median, p90 hoặc p95.
5. Đo fit, preprocessing và inference riêng khi cần.
6. Tránh chạy benchmark đồng thời nhiều tiến trình gây tranh chấp tài nguyên.
7. Ghi lại phần cứng, phiên bản thư viện và cấu hình benchmark.

Một lần đo đơn lẻ dễ bị ảnh hưởng bởi cache, tải hệ thống, JIT hoặc khởi tạo runtime.

## 4. Độ ổn định của cấu hình

Độ ổn định không chỉ là metric cao. Nó mô tả mức độ kết quả và quyết định lựa chọn thay đổi khi dữ liệu hoặc điều kiện huấn luyện thay đổi hợp lý.

### 4.1. Performance stability

Đo chất lượng qua nhiều fold hoặc lần lặp:

\[
\bar Q=\frac{1}{R}\sum_{r=1}^{R}Q_r
\]

\[
s_Q=
\sqrt{
\frac{1}{R-1}\sum_{r=1}^{R}(Q_r-\bar Q)^2
}.
\]

Trong đó \(Q_r\) là metric ở lần đánh giá thứ r. Có thể báo cáo:

- Mean và standard deviation.
- Median và interquartile range.
- Min/max hoặc phân vị thấp như p10.
- Tỷ lệ lần đánh giá đạt ngưỡng chất lượng.

Độ lệch chuẩn thấp cho thấy kết quả ít dao động trong các lần đánh giá đã thực hiện. Nó không tự động chứng minh mô hình tổng quát hóa tốt trên mọi phân phối.

### 4.2. Hyperparameter stability

Nếu chạy tìm kiếm trên nhiều split hoặc seed, hãy xem cấu hình được chọn có thay đổi nhiều không:

- Cùng một vùng learning rate hoặc regularization có thường được chọn không?
- Độ sâu cây tối ưu có dao động mạnh không?
- Mô hình được chọn có đổi giữa các thuật toán khác nhau không?

Nếu cấu hình tối ưu thay đổi mạnh giữa các lần lặp nhưng chất lượng gần tương đương, có thể tồn tại một vùng cấu hình tốt thay vì một điểm tối ưu rõ ràng.

### 4.3. Feature-selection stability

Với mô hình chọn feature, có thể đo tần suất mỗi feature được chọn qua các lần lặp:

\[
\operatorname{SelectionFrequency}(j)=
\frac{\text{số lần feature j được chọn}}{R}.
\]

Một tập feature có chất lượng cao nhưng thay đổi mạnh giữa các split có thể khó giải thích hoặc vận hành. Khi cần giải thích, độ ổn định lựa chọn feature có thể là mục tiêu riêng.

### 4.4. Prediction stability

Có thể đo mức đồng thuận của dự đoán giữa các lần huấn luyện, hoặc độ thay đổi xác suất dự đoán trên cùng một tập đầu vào. Cần phân biệt:

- Ổn định số metric tổng hợp.
- Ổn định danh sách feature.
- Ổn định nhãn hoặc score cho từng đối tượng.

Hai mô hình có F1 trung bình giống nhau vẫn có thể bất đồng trên nhiều mẫu cụ thể.

### 4.5. Không đồng nhất standard deviation của CV với confidence interval

Các fold trong cross-validation có tập train chồng lấn, vì vậy điểm số giữa các fold không độc lập hoàn toàn. Standard deviation qua fold là mô tả biến động theo split; không nên tự động chia cho căn bậc hai số fold rồi gọi kết quả là standard error chính xác.

Nếu cần khoảng tin cậy cho metric trên tập test, hãy dùng phương pháp phù hợp như bootstrap. Nếu cần đánh giá cả quy trình lựa chọn cấu hình, cân nhắc nested cross-validation hoặc một tập test độc lập.

## 5. Pareto dominance và Pareto frontier

Pareto frontier là công cụ quan trọng để loại các cấu hình rõ ràng kém hơn mà không cần gán trọng số chủ quan ngay từ đầu.

### 5.1. Khi nào một cấu hình bị trội?

Giả sử mọi mục tiêu đã được quy về hướng càng lớn càng tốt. Cấu hình A trội cấu hình B nếu:

1. A không kém B ở mọi mục tiêu.
2. A tốt hơn B ở ít nhất một mục tiêu.

Ký hiệu:

\[
A\succeq B
\]

nếu A trội B theo định nghĩa trên.

Ví dụ:

| Cấu hình | F1 (maximize) | Latency ms (minimize) | F1 std (minimize) |
| --- | ---: | ---: | ---: |
| A | 0,91 | 12 | 0,015 |
| B | 0,89 | 18 | 0,020 |

A tốt hơn B ở cả ba mục tiêu: F1 cao hơn, latency thấp hơn và độ lệch F1 nhỏ hơn. B bị A trội nên không có lý do chọn B nếu chỉ xét ba mục tiêu này và các điều kiện khác giống nhau.

Ngược lại:

| Cấu hình | F1 | Latency ms | F1 std |
| --- | ---: | ---: | ---: |
| C | 0,94 | 35 | 0,030 |
| D | 0,91 | 10 | 0,012 |

C có F1 cao hơn, còn D nhanh và ổn định hơn. Không cấu hình nào trội cấu hình còn lại.

### 5.2. Pareto frontier

Pareto frontier là tập các cấu hình không bị cấu hình nào khác trội. Mỗi cấu hình trên frontier đại diện cho một đánh đổi khác nhau.

Một cấu hình ngoài frontier có thể bị loại khỏi danh sách lựa chọn nếu các mục tiêu, ràng buộc và điều kiện đo đã được xác định nhất quán.

Frontier được tính từ các giá trị quan sát, nên chênh lệch rất nhỏ có thể chỉ là nhiễu của validation hoặc benchmark. Không nên coi mọi điểm nằm trên frontier là khác biệt có ý nghĩa. Có thể dùng ngưỡng tương đương thực tế, epsilon-dominance sau khi chuẩn hóa mục tiêu hoặc phân tích độ bất định của chênh lệch để tránh diễn giải quá mức.

### 5.3. Pareto không chọn hộ cấu hình cuối

Pareto frontier không nói cấu hình nào tốt nhất cho mọi hệ thống. Nó chỉ loại các phương án bị trội. Quyết định cuối cần thêm yêu cầu như:

- F1 tối thiểu phải đạt.
- Latency p95 tối đa.
- RAM tối đa.
- Mức biến động chất lượng chấp nhận được.
- Chi phí vận hành hoặc khả năng giải thích.

## 6. Các chiến lược chọn từ Pareto frontier

### 6.1. Ràng buộc trước, tối ưu sau (epsilon-constraint)

Đặt điều kiện bắt buộc:

\[
Q(c)\ge Q_{\min},
\qquad
L(c)\le L_{\max},
\qquad
V(c)\le V_{\max}.
\]

Trong các cấu hình thỏa điều kiện, tối ưu mục tiêu ưu tiên, ví dụ chọn latency thấp nhất.

Đây thường là cách dễ giải thích với đội sản phẩm: chất lượng phải đạt ngưỡng, hệ thống phải đáp ứng SLA, rồi mới tối ưu chi phí.

### 6.2. Weighted sum

Chuẩn hóa các mục tiêu thành utility cùng chiều, rồi tính:

\[
U(c)=
w_Q u_Q(c)+
w_L u_L(c)+
w_V u_V(c),
\]

với:

\[
w_Q+w_L+w_V=1,\qquad w_i\ge0.
\]

Ví dụ, \(u_Q\) cao khi F1 cao, \(u_L\) cao khi latency thấp, \(u_V\) cao khi độ lệch chất lượng thấp.

Trọng số phải phản ánh ưu tiên thực tế. Nếu không chuẩn hóa, một metric có đơn vị lớn có thể chi phối tổng chỉ vì thang đo.

Weighted sum dễ sử dụng nhưng có thể bỏ sót một số điểm Pareto trên frontier không lồi. Kết quả cũng nhạy với cách chuẩn hóa và lựa chọn trọng số.

### 6.3. Lexicographic optimization

Đặt thứ tự ưu tiên:

1. Trước hết đạt chất lượng tối thiểu.
2. Trong nhóm đạt chất lượng, chọn cấu hình ổn định nhất.
3. Nếu độ ổn định tương đương, chọn cấu hình nhanh nhất.

Phương pháp này hữu ích khi có thứ tự ưu tiên rõ ràng và không muốn đánh đổi một mục tiêu quan trọng để cải thiện mục tiêu ít quan trọng hơn.

### 6.4. One-standard-error rule

Trong một số quy trình, có thể chọn cấu hình đơn giản hoặc nhanh hơn nếu chất lượng nằm trong một standard error của cấu hình tốt nhất. Ý tưởng là tránh chọn mô hình phức tạp hơn chỉ vì chênh lệch điểm nhỏ so với nhiễu đánh giá.

Tuy nhiên, standard error từ CV cần được diễn giải cẩn thận vì các fold có phụ thuộc. Quy tắc này là heuristic lựa chọn, không phải kiểm định chứng minh hai cấu hình tương đương.

### 6.5. Minimax hoặc tối ưu theo trường hợp xấu

Nếu hệ thống cần tránh hiệu năng sụt mạnh ở một nhóm hoặc split, có thể tối ưu metric thấp nhất hoặc phân vị thấp:

\[
\max_c \min_r Q_r(c).
\]

Hoặc đặt điều kiện:

\[
Q_{p10}(c)\ge Q_{\min}.
\]

Cách này ưu tiên độ bền vững trong trường hợp xấu, nhưng nhạy với outlier và số lần lặp. Cần đủ lần đánh giá để ước lượng phân vị thấp có ý nghĩa.

### 6.6. Chiến lược tìm kiếm nhiều mục tiêu

Pareto frontier là cách chọn từ tập ứng viên; cách tạo tập ứng viên có thể khác nhau:

- Grid Search và Random Search: dễ triển khai, đánh giá từng cấu hình rồi lọc frontier. Random Search thường phủ không gian liên tục hiệu quả hơn khi chỉ một vài chiều siêu tham số thật sự quan trọng.
- Bayesian optimization đa mục tiêu: dùng surrogate model để đề xuất cấu hình có khả năng cải thiện frontier, hữu ích khi mỗi lần huấn luyện tốn kém.
- Thuật toán tiến hóa như NSGA-II: duy trì quần thể cấu hình và tìm đồng thời nhiều điểm đánh đổi, phù hợp khi không muốn gộp mục tiêu thành một utility duy nhất.
- Successive Halving hoặc Hyperband: phân bổ tài nguyên theo từng vòng và loại sớm cấu hình yếu. Cần kiểm tra việc đánh giá sớm có dự đoán đúng hiệu năng cuối hay không; cấu hình học chậm có thể bị loại quá sớm.

Không có thuật toán tìm kiếm nào thay thế được việc định nghĩa đúng metric, split, benchmark và quy tắc chọn cuối. Một frontier chỉ có ý nghĩa khi dữ liệu đánh giá các cấu hình có thể so sánh được.

## 7. Chuẩn hóa mục tiêu trước khi kết hợp

Không nên cộng trực tiếp F1, milliseconds, MB và standard deviation vào một utility vì chúng khác đơn vị.

### 7.1. Min-max normalization

Với mục tiêu cần tối đa hóa:

\[
u(x)=\frac{x-x_{\min}}{x_{\max}-x_{\min}}.
\]

Với chi phí cần tối thiểu hóa:

\[
u(x)=\frac{x_{\max}-x}{x_{\max}-x_{\min}}.
\]

Sau chuẩn hóa, utility nằm trong [0,1] nếu giá trị nằm trong khoảng dùng để chuẩn hóa.

### 7.2. Những điều cần cẩn trọng

- Nếu \(x_{\max}=x_{\min}\), mục tiêu không phân biệt các cấu hình trong tập hiện tại; cần xử lý riêng.
- Min-max phụ thuộc các giá trị cực trị.
- Thêm cấu hình mới có thể thay đổi utility của mọi cấu hình cũ.
- Chuẩn hóa không biến mục tiêu không quan trọng thành mục tiêu quan trọng; trọng số vẫn do người ra quyết định xác định.
- Có thể dùng ngưỡng nghiệp vụ thay cho min-max, ví dụ latency 20 ms là giới hạn chấp nhận.

Nên giữ cả giá trị metric thô và utility chuẩn hóa trong báo cáo để người đọc có thể kiểm tra.

## 8. Thiết kế thí nghiệm so sánh cấu hình

### 8.1. Chốt protocol trước khi tìm kiếm

Trước khi chạy:

1. Chọn metric chất lượng chính và metric phụ.
2. Xác định mục tiêu tốc độ: fit time, latency, throughput hay tài nguyên.
3. Xác định thước đo ổn định: std qua repeated CV, phân vị thấp, feature selection frequency hay prediction agreement.
4. Chọn split phù hợp với dữ liệu: stratified, group hoặc time-based.
5. Cố định tập fold và seed dùng để so sánh các cấu hình.
6. Chốt điều kiện benchmark phần cứng, batch size, warm-up và số lần đo.
7. Xác định các ràng buộc loại trừ trước khi nhìn kết quả.

### 8.2. Dùng cùng split để so sánh công bằng

Các cấu hình cần được đánh giá trên cùng fold. Khi đó, chênh lệch metric ít bị nhiễu bởi việc cấu hình này tình cờ gặp fold dễ hơn cấu hình kia.

Với dữ liệu nhóm hoặc thời gian, phải giữ nguyên nguyên tắc tách nhóm hoặc thứ tự thời gian trong mọi cấu hình. Không được dùng split ngẫu nhiên nếu nó gây leakage.

### 8.3. Repeated cross-validation

Repeated K-fold hoặc Repeated Stratified K-fold tạo nhiều lần chia để đánh giá độ biến động. Dùng cùng các lần chia cho mọi cấu hình.

Điểm số qua các fold không độc lập hoàn toàn. Hãy dùng mean/std như mô tả ổn định theo protocol, không tự diễn giải thành CI thống kê chính xác.

### 8.4. Random seed không phải siêu tham số để chọn kết quả đẹp

Seed có thể ảnh hưởng đến khởi tạo, thứ tự minibatch hoặc quá trình ngẫu nhiên của thuật toán. Nên đánh giá một tập seed đã định trước và báo mean/dispersion.

Không nên thử nhiều seed rồi chọn seed có metric cao nhất để báo cáo. Điều đó là chọn lọc kết quả và làm đánh giá lạc quan.

Ví dụ code bên dưới cố định random_state của từng estimator và đo biến động do repeated splits. Nếu cần đo thêm biến động do tính ngẫu nhiên của thuật toán, hãy lặp toàn bộ quy trình với một danh sách seed đã định trước, dùng cùng protocol chia dữ liệu cho các cấu hình và tổng hợp cả hai nguồn biến động. Không trộn hai nguồn này mà không ghi rõ.

## 9. Quy trình lựa chọn cấu hình đề xuất

Một quy trình thực tế:

1. **Xác định mục tiêu:** chất lượng, tốc độ, ổn định và các giới hạn bắt buộc.
2. **Tạo không gian cấu hình:** thuật toán, siêu tham số, preprocessing và threshold nếu phù hợp.
3. **Chạy validation:** dùng cùng split hoặc repeated CV cho mọi cấu hình.
4. **Thu thập chất lượng:** mean, std, phân vị và metric theo lớp/nhóm khi cần.
5. **Đo tốc độ:** fit time trong CV và inference latency trên môi trường benchmark riêng.
6. **Lập bảng kết quả:** giữ metric thô, điều kiện đo và tài nguyên.
7. **Tìm Pareto frontier:** loại cấu hình bị trội.
8. **Áp dụng quy tắc lựa chọn:** ngưỡng chất lượng/SLA, utility có trọng số hoặc thứ tự ưu tiên.
9. **Kiểm tra độ nhạy:** thay đổi seed, split hoặc trọng số hợp lý để xem lựa chọn có đảo chiều không.
10. **Refit và đánh giá cuối:** huấn luyện cấu hình đã chốt trên dữ liệu phát triển, đánh giá test độc lập một lần.

Nếu đã thử rất nhiều cấu hình và chọn cấu hình tốt nhất theo CV, điểm CV của cấu hình thắng có thể lạc quan do selection bias. Nested cross-validation hoặc một test set độc lập chưa được dùng trong lựa chọn giúp đánh giá quy trình lựa chọn đáng tin cậy hơn.

## 10. Ví dụ Python: đánh giá chất lượng, ổn định và tốc độ

Ví dụ dưới đây so sánh Logistic Regression và Random Forest trên cùng các repeated stratified folds. Code đo:

- Mean và standard deviation của macro F1.
- Mean fit time qua các fold.
- Latency p50/p95 theo thời gian xử lý một batch benchmark.

Tập test được giữ riêng; ví dụ không dùng nó để chọn cấu hình.

```python
import time
import numpy as np
import pandas as pd

from sklearn.datasets import make_classification
from sklearn.model_selection import (
    train_test_split,
    RepeatedStratifiedKFold,
    cross_validate,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

X, y = make_classification(
    n_samples=1800,
    n_features=30,
    n_informative=12,
    n_redundant=6,
    n_classes=3,
    n_clusters_per_class=1,
    weights=[0.70, 0.20, 0.10],
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

candidates = [
    (
        "logreg_C_0.1",
        make_pipeline(
            StandardScaler(),
            LogisticRegression(C=0.1, max_iter=3000),
        ),
    ),
    (
        "logreg_C_1",
        make_pipeline(
            StandardScaler(),
            LogisticRegression(C=1.0, max_iter=3000),
        ),
    ),
    (
        "rf_200_depth8",
        RandomForestClassifier(
            n_estimators=200,
            max_depth=8,
            n_jobs=1,
            random_state=42,
        ),
    ),
    (
        "rf_400_unbounded",
        RandomForestClassifier(
            n_estimators=400,
            max_depth=None,
            n_jobs=1,
            random_state=42,
        ),
    ),
]

cv = RepeatedStratifiedKFold(
    n_splits=5,
    n_repeats=3,
    random_state=123,
)

rng = np.random.default_rng(123)
probe_size = min(128, len(X_train))
probe_indices = rng.choice(
    len(X_train),
    size=probe_size,
    replace=False,
)
X_probe = X_train[probe_indices]

rows = []

for name, estimator in candidates:
    cv_result = cross_validate(
        estimator,
        X_train,
        y_train,
        scoring="f1_macro",
        cv=cv,
        n_jobs=1,
        return_train_score=False,
    )

    fitted_model = estimator.fit(X_train, y_train)

    # Warm-up trước khi đo inference.
    for _ in range(5):
        fitted_model.predict(X_probe)

    batch_times_ms = []
    for _ in range(100):
        start = time.perf_counter()
        fitted_model.predict(X_probe)
        elapsed_ms = (time.perf_counter() - start) * 1000
        batch_times_ms.append(elapsed_ms)

    batch_times_ms = np.asarray(batch_times_ms)
    per_sample_ms = batch_times_ms / len(X_probe)

    rows.append({
        "config": name,
        "quality_mean": cv_result["test_score"].mean(),
        "quality_std": cv_result["test_score"].std(ddof=1),
        "fit_time_mean_s": cv_result["fit_time"].mean(),
        "fit_time_total_s": cv_result["fit_time"].sum(),
        "cv_score_time_mean_s": cv_result["score_time"].mean(),
        "inference_p50_ms_per_sample": np.percentile(
            per_sample_ms, 50
        ),
        "inference_p95_ms_per_sample": np.percentile(
            per_sample_ms, 95
        ),
    })

results = pd.DataFrame(rows).sort_values(
    "quality_mean",
    ascending=False,
)
print(results.to_string(index=False))
```

quality_std là độ lệch chuẩn mô tả qua các fold/lần lặp, không phải standard error độc lập. fit_time_mean_s là thời gian fit trung bình mỗi fold. cv_score_time_mean_s là thời gian chấm điểm trong CV; latency benchmark riêng được đo sau warm-up trên cùng một batch probe. Giá trị latency ở đây là thời gian batch chia cho số mẫu, không phải phân phối latency của từng request độc lập trong production.

fit_time_total_s là tổng fit time của các fold trong lần chạy CV đó, hữu ích để so sánh chi phí tính toán của protocol tìm kiếm. Nó không bao gồm mọi overhead của tiến trình, tải dữ liệu hoặc triển khai.

Trong benchmark thật, cần đo thêm batch size 1 nếu hệ thống phục vụ request đơn lẻ, concurrency, preprocessing, memory và phần cứng mục tiêu. Không dùng số đo từ máy phát triển để khẳng định SLA production.

## 11. Ví dụ Python: tìm Pareto frontier

Đoạn code sau giả định:

- quality_mean: càng cao càng tốt.
- quality_std: càng thấp càng tốt.
- fit_time_total_s: tổng thời gian fit qua các fold, càng thấp càng tốt.
- inference_p95_ms_per_sample: càng thấp càng tốt.

Hàm chuyển tất cả mục tiêu về hướng tối đa hóa rồi tìm các cấu hình không bị trội.

```python
import numpy as np
import pandas as pd


def pareto_frontier(
    frame,
    maximize_columns,
    minimize_columns,
):
    columns = maximize_columns + minimize_columns
    values = frame[columns].to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError("Các mục tiêu phải là số hữu hạn.")

    # Chuyển mọi mục tiêu thành hướng maximize.
    objective_values = values.copy()
    for column in minimize_columns:
        index = columns.index(column)
        objective_values[:, index] *= -1

    dominated = np.zeros(len(frame), dtype=bool)

    for i, candidate in enumerate(objective_values):
        at_least_as_good = np.all(
            objective_values >= candidate,
            axis=1,
        )
        strictly_better = np.any(
            objective_values > candidate,
            axis=1,
        )
        dominated[i] = np.any(
            at_least_as_good & strictly_better
        )

    return frame.loc[~dominated].copy()


frontier = pareto_frontier(
    results,
    maximize_columns=["quality_mean"],
    minimize_columns=[
        "quality_std",
        "fit_time_total_s",
        "inference_p95_ms_per_sample",
    ],
)

print("Pareto frontier:")
print(frontier.to_string(index=False))
```

Hàm trên chỉ xét các cột được khai báo. Nếu còn giới hạn RAM, kích thước mô hình hoặc metric nghiệp vụ khác, cần thêm chúng vào bước lọc/ràng buộc hoặc mục tiêu Pareto. Các cấu hình trùng nhau hoàn toàn có thể cùng nằm trên frontier vì không cấu hình nào strictly better hơn cấu hình kia; có thể loại bản trùng theo quy tắc riêng nếu cần.

## 12. Ví dụ Python: chọn cấu hình bằng ngưỡng và utility

Pareto frontier có thể còn nhiều cấu hình. Ví dụ dưới đây áp dụng hai bước:

1. Loại cấu hình không đạt ngưỡng chất lượng, ổn định hoặc latency.
2. Trong số còn lại, xếp hạng bằng utility đã chuẩn hóa.

Các ngưỡng và trọng số là ví dụ; cần thay bằng yêu cầu thật của ứng dụng.

```python
def minmax_utility(series, higher_is_better=True):
    low = series.min()
    high = series.max()
    if np.isclose(high, low):
        return pd.Series(
            np.ones(len(series)),
            index=series.index,
        )

    if higher_is_better:
        return (series - low) / (high - low)
    return (high - series) / (high - low)


MIN_QUALITY = 0.80
MAX_QUALITY_STD = 0.04
MAX_P95_MS_PER_SAMPLE = 0.20

feasible = frontier.loc[
    (frontier["quality_mean"] >= MIN_QUALITY)
    & (frontier["quality_std"] <= MAX_QUALITY_STD)
    & (
        frontier["inference_p95_ms_per_sample"]
        <= MAX_P95_MS_PER_SAMPLE
    )
].copy()

if feasible.empty:
    print("Không có cấu hình nào đáp ứng tất cả ràng buộc.")
else:
    feasible["u_quality"] = minmax_utility(
        feasible["quality_mean"],
        higher_is_better=True,
    )
    feasible["u_stability"] = minmax_utility(
        feasible["quality_std"],
        higher_is_better=False,
    )
    feasible["u_latency"] = minmax_utility(
        feasible["inference_p95_ms_per_sample"],
        higher_is_better=False,
    )

    feasible["utility"] = (
        0.50 * feasible["u_quality"]
        + 0.25 * feasible["u_stability"]
        + 0.25 * feasible["u_latency"]
    )

    selected = feasible.sort_values(
        "utility",
        ascending=False,
    ).iloc[0]

    print("Selected configuration:", selected["config"])
    print("Utility:", selected["utility"])
```

Utility chỉ có ý nghĩa tương đối trong tập cấu hình đang so sánh vì min-max phụ thuộc các giá trị cực trị. Nếu thêm cấu hình mới, điểm utility có thể đổi. Trong hệ thống quan trọng, nên dùng ngưỡng nghiệp vụ rõ ràng trước, rồi dùng utility để xếp hạng phần còn lại; luôn lưu metric thô để kiểm tra quyết định.

## 13. Nested validation và selection bias

Khi thử nhiều cấu hình, một cấu hình có điểm validation cao nhất có thể thắng một phần do may mắn của split. Càng thử nhiều cấu hình, nguy cơ chọn trúng một kết quả lạc quan càng tăng.

### 13.1. Tách inner và outer evaluation

Nested cross-validation dùng:

- Inner CV để tìm siêu tham số và chọn cấu hình.
- Outer CV để đánh giá hiệu năng của toàn bộ quy trình lựa chọn.

Mỗi outer fold giữ riêng phần đánh giá; mọi preprocessing, feature selection và hyperparameter search chỉ diễn ra trong outer training portion.

### 13.2. Khi có tập test độc lập

Một quy trình đơn giản hơn:

1. Dùng train/validation hoặc CV trên tập phát triển để tìm Pareto frontier và chọn cấu hình.
2. Chốt metric, ngưỡng và cấu hình.
3. Refit trên toàn bộ dữ liệu phát triển theo quy trình đã định.
4. Đánh giá test một lần.

Không chọn lại cấu hình sau khi nhìn test. Nếu test được dùng để thay đổi trọng số utility, ngưỡng SLA hoặc danh sách mô hình, nó đã tham gia lựa chọn và không còn là đánh giá cuối độc lập.

## 14. Đọc bảng kết quả và ra quyết định

Khi đọc bảng multi-objective, hãy hỏi:

1. Cấu hình nào đạt ngưỡng chất lượng bắt buộc?
2. Cấu hình nào đáp ứng latency, memory và throughput?
3. Chất lượng có ổn định qua fold, seed hoặc nhóm dữ liệu không?
4. Chênh lệch chất lượng có đủ lớn để biện minh cho chi phí tốc độ không?
5. Cấu hình được chọn có nằm trên Pareto frontier không?
6. Kết quả có nhạy với split, seed, benchmark hoặc trọng số utility không?
7. Có mục tiêu quan trọng nào chưa được đo như calibration, fairness, explainability hoặc chi phí vận hành không?

Ví dụ cách diễn giải:

> Cấu hình A có macro F1 cao nhất, nhưng latency p95 vượt SLA 30 ms. Cấu hình B đạt F1 thấp hơn 0,004, latency dưới SLA và độ lệch giữa các fold nhỏ hơn. Vì yêu cầu triển khai ưu tiên SLA và độ ổn định, B là lựa chọn phù hợp hơn trong các cấu hình đạt ngưỡng chất lượng.

Chênh lệch metric nhỏ cần được đặt trong bối cảnh độ bất định. Nếu các cấu hình có chất lượng gần nhau trong phạm vi nhiễu đánh giá, tốc độ, độ ổn định và khả năng vận hành có thể là tiêu chí phân biệt hợp lý.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chọn cấu hình chỉ theo metric cao nhất | Có thể vượt SLA hoặc quá tốn tài nguyên | Định nghĩa nhiều mục tiêu và ràng buộc |
| Cộng trực tiếp F1 với milliseconds | Utility không có ý nghĩa do khác đơn vị | Chuẩn hóa hoặc dùng epsilon constraints |
| Chỉ đo fit time | Không biết tốc độ phục vụ dự đoán | Đo latency và throughput riêng |
| Dùng CV score time làm production latency | Benchmark không tương ứng workload thật | Đo inference riêng trên phần cứng triển khai |
| Đo latency một lần | Kết quả nhạy với tải máy và warm-up | Warm-up, lặp lại, báo median/p95 |
| So sánh cấu hình trên split khác nhau | Chênh lệch bị lẫn với độ khó split | Dùng cùng fold/split |
| Chọn seed tốt nhất | Báo cáo lạc quan do chọn lọc | Định trước seed và báo phân phối |
| Gọi std giữa fold là CI | Diễn giải sai bất định thống kê | Nêu rõ đây là độ biến động mô tả |
| Chọn cấu hình từ Pareto mà không có tiêu chí nghiệp vụ | Không có quyết định duy nhất | Đặt ngưỡng, trọng số hoặc thứ tự ưu tiên |
| Bỏ qua cấu hình không đạt ràng buộc | Có thể chọn mô hình không triển khai được | Lọc feasibility trước khi xếp hạng |
| Chuẩn hóa utility theo dữ liệu test | Dùng test để lựa chọn | Chuẩn hóa và chọn trên validation |
| Chọn mô hình rồi tiếp tục chỉnh trên test | Selection bias | Giữ test cuối độc lập |
| Tối ưu mean nhưng bỏ qua worst-case | Mô hình có thể thất bại ở một số nhóm | Theo dõi phân vị thấp và metric theo nhóm |
| Coi độ ổn định metric là độ ổn định feature | Bỏ qua biến động giải thích | Đo riêng performance, feature và prediction stability |

## 16. Bài tập thực hành và tự đối chiếu

### Bài 1 — Nhận diện cấu hình bị trội

Ba cấu hình có kết quả:

| Cấu hình | Macro F1 | Latency ms | F1 std |
| --- | ---: | ---: | ---: |
| A | 0,90 | 10 | 0,02 |
| B | 0,88 | 15 | 0,03 |
| C | 0,92 | 25 | 0,04 |

Giả sử F1 cần tối đa hóa, latency và F1 std cần tối thiểu hóa:

1. Cấu hình nào bị trội?
2. Cấu hình nào nằm trên Pareto frontier?
3. Vì sao không thể kết luận A hay C luôn tốt nhất?

### Bài 2 — Chọn theo ràng buộc

Hệ thống có yêu cầu:

- Macro F1 tối thiểu 0,89.
- Inference p95 không vượt 20 ms.
- F1 std không vượt 0,025.

Từ bảng Bài 1, cấu hình nào khả thi? Nếu có nhiều cấu hình khả thi, nên dùng tiêu chí gì để chọn tiếp?

### Bài 3 — Weighted utility

Một nhóm chuẩn hóa ba utility:

- Quality utility = 0,9.
- Stability utility = 0,8.
- Latency utility = 0,5.

Trọng số lần lượt là 0,5; 0,3; 0,2.

Tính utility tổng và giải thích vì sao thay đổi trọng số có thể làm thay đổi cấu hình được chọn.

### Bài 4 — Độ ổn định qua repeated CV

Hai cấu hình có kết quả:

- A: F1 mean = 0,91; std = 0,04.
- B: F1 mean = 0,90; std = 0,01.

Nếu hệ thống cần hiệu năng ổn định giữa các lần chia dữ liệu, hãy phân tích đánh đổi. Vì sao không nên chỉ nhìn mean?

### Bài 5 — Đo tốc độ

Một mô hình có fit time 2 phút và inference p95 80 ms; mô hình khác có fit time 20 phút và inference p95 8 ms.

1. Mô hình nào phù hợp nếu cần retrain hàng giờ nhưng chỉ có vài request mỗi ngày?
2. Mô hình nào phù hợp nếu retrain hàng tháng nhưng cần phản hồi nhanh cho hàng nghìn request mỗi giây?
3. Cần đo thêm những gì trước khi quyết định triển khai?

### Bài 6 — Thiết kế protocol

Bạn so sánh 30 cấu hình trên dữ liệu phân loại mất cân bằng, nhiều khách hàng có nhiều giao dịch. Hãy đề xuất:

1. Cách chia fold.
2. Cách đo chất lượng và độ ổn định.
3. Cách benchmark inference.
4. Cách xây dựng Pareto frontier và chốt cấu hình.
5. Cách đánh giá cuối để hạn chế selection bias.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** B bị A trội vì A có F1 cao hơn, latency thấp hơn và std thấp hơn. A và C không trội nhau: C có F1 cao hơn nhưng chậm và biến động hơn. Pareto frontier gồm A và C.

**Bài 2.** A khả thi vì F1=0,90, latency=10 ms và std=0,02. B không đạt F1 tối thiểu và std vượt giới hạn. C không đạt latency và std. A là cấu hình khả thi duy nhất trong bảng.

**Bài 3.** Utility = 0,5×0,9 + 0,3×0,8 + 0,2×0,5 = 0,79. Nếu tăng trọng số latency, cấu hình nhanh hơn có thể được ưu tiên; nếu tăng trọng số quality, cấu hình có F1 cao hơn có thể thắng. Trọng số phản ánh ưu tiên nghiệp vụ.

**Bài 4.** A có mean cao hơn 0,01 nhưng std gấp bốn lần B. Nếu cần ổn định, B có thể phù hợp hơn dù điểm trung bình thấp hơn. Cần xem phân phối điểm, số lần lặp và metric theo nhóm; std CV là mô tả biến động, không phải CI tự động.

**Bài 5.** Nếu retrain hàng giờ là chi phí chính và request ít, mô hình fit nhanh có thể phù hợp. Nếu inference phục vụ hàng nghìn request mỗi giây, mô hình inference nhanh có thể phù hợp dù fit lâu. Cần đo throughput, batch size, concurrency, memory, phần cứng, cold start, preprocessing và SLA thực tế.

**Bài 6.** Dùng GroupKFold hoặc StratifiedGroupKFold nếu cần giữ khách hàng không xuất hiện đồng thời ở train và validation; chọn cách stratify phù hợp với nhãn. Đo macro F1/per-class recall và độ biến động qua các fold/lặp. Benchmark latency trên cùng phần cứng, batch và warm-up. Tìm frontier theo quality, stability, fit cost và latency; áp dụng ràng buộc nghiệp vụ. Dùng nested CV hoặc test độc lập chưa tham gia lựa chọn để đánh giá cuối.

</details>

## Tổng kết

- Chọn cấu hình là bài toán nhiều mục tiêu khi chất lượng, tốc độ và độ ổn định xung đột.
- Chất lượng phải dùng metric phản ánh chi phí lỗi; tốc độ cần đo fit, inference latency, throughput và tài nguyên đúng bối cảnh.
- Độ ổn định có thể là biến động metric, hyperparameter, feature selection hoặc prediction; cần đo riêng từng loại.
- Pareto dominance loại cấu hình bị trội; Pareto frontier giữ lại các phương án đánh đổi hợp lý.
- Chọn cấu hình cuối bằng ràng buộc, weighted utility, lexicographic priority hoặc tiêu chí trường hợp xấu.
- Chuẩn hóa mục tiêu trước khi kết hợp và luôn giữ metric thô để kiểm tra.
- So sánh công bằng cần cùng split, seed được định trước và benchmark tốc độ nhất quán.
- Standard deviation giữa fold là mô tả biến động, không tự động là confidence interval.
- Dùng validation/nested CV để lựa chọn và giữ test độc lập cho đánh giá cuối.

Một cấu hình tốt là cấu hình đáp ứng mục tiêu chất lượng trong giới hạn tốc độ, tài nguyên và độ ổn định mà hệ thống yêu cầu. Pareto frontier giúp thu hẹp các lựa chọn; tiêu chí nghiệp vụ và protocol đánh giá độc lập quyết định cấu hình cuối cùng.
