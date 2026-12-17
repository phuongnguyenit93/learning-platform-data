# Phân biệt mất cân bằng tự nhiên với sai lệch lấy mẫu

Trong bài toán phân loại, một lớp có thể xuất hiện ít hơn lớp còn lại rất nhiều. Ví dụ, chỉ một phần nhỏ giao dịch là gian lận, một tỷ lệ thấp thiết bị thực sự hỏng hoặc một số ít khách hàng rời bỏ dịch vụ. Đây có thể là **mất cân bằng tự nhiên**: tỷ lệ lớp hiếm phản ánh đúng quần thể mà hệ thống cần dự đoán.

Tuy nhiên, tỷ lệ lớp trong tập dữ liệu cũng có thể bị thay đổi bởi cách thu thập. Một khảo sát chỉ gửi cho khách hàng thường xuyên, một bộ dữ liệu y tế chỉ ghi nhận người đã đến bệnh viện hoặc một tập huấn luyện cố ý lấy nhiều ca bệnh hơn ca khỏe mạnh có thể có tỷ lệ lớp khác quần thể triển khai. Khi cơ chế chọn mẫu làm một số đối tượng có cơ hội được đưa vào dữ liệu khác những đối tượng khác, ta có thể gặp **sai lệch lấy mẫu (sampling bias)**.

Hai hiện tượng này không giống nhau. Mất cân bằng tự nhiên mô tả tỷ lệ lớp của quần thể mục tiêu; sai lệch lấy mẫu mô tả cách dữ liệu quan sát được hình thành. Một tập dữ liệu có thể vừa mất cân bằng tự nhiên vừa bị sai lệch lấy mẫu. Ngược lại, một tập dữ liệu có tỷ lệ lớp cân bằng vẫn có thể bị sai lệch nếu cách chọn đối tượng làm thiếu những nhóm quan trọng hoặc làm thay đổi mối quan hệ giữa đặc trưng và nhãn.

Bài học này giúp người học kiểm tra nguồn gốc tỷ lệ lớp trước khi áp dụng class weights, over-sampling hoặc under-sampling. Ta sẽ phân tích population prevalence, selection mechanism, case-control sampling, xác suất chọn mẫu, trọng số nghịch đảo xác suất, ảnh hưởng đến calibration và cách thiết kế validation/test để phản ánh đúng môi trường triển khai.

Sau bài học, người học có thể:

1. Phân biệt mất cân bằng tự nhiên với sai lệch lấy mẫu.
2. Giải thích population, sample, prevalence và selection mechanism.
3. Nhận diện các cơ chế lấy mẫu có thể làm thay đổi tỷ lệ lớp hoặc thành phần đặc trưng.
4. Phân biệt case-control sampling với lấy mẫu đại diện.
5. Xác định khi nào class prior bị thay đổi nhưng phân phối đặc trưng trong từng lớp vẫn giữ nguyên.
6. Giải thích vì sao resampling không tự sửa mọi loại sampling bias.
7. Dùng sampling weights hoặc prior correction khi giả định phù hợp.
8. Thiết kế train/validation/test theo population và mục tiêu triển khai.
9. Tránh leakage khi resampling và tiền xử lý.
10. Dùng scikit-learn để kiểm tra tỷ lệ lớp, đánh giá theo mẫu tự nhiên và xây dựng pipeline.
11. Diễn giải ví dụ số và lựa chọn phương pháp xử lý có căn cứ.

## 1. Các khái niệm nền tảng

### 1.1. Population và sample

- **Population (quần thể mục tiêu):** toàn bộ đối tượng mà mô hình sẽ dự đoán trong thực tế, tại phạm vi địa lý, thời gian và điều kiện đã xác định.
- **Sample (mẫu quan sát):** các đối tượng thực sự được thu thập và đưa vào tập dữ liệu.
- **Sampling frame (khung lấy mẫu):** danh sách hoặc cơ chế xác định những đối tượng có thể được chọn.
- **Selection mechanism (cơ chế chọn mẫu):** quy tắc quyết định đối tượng nào được quan sát, được gán nhãn hoặc được đưa vào dữ liệu.
- **Prevalence (tỷ lệ hiện mắc/tỷ lệ lớp dương):** tỷ lệ đối tượng thuộc lớp dương trong quần thể hoặc mẫu đang xét.

Khi nói prevalence, luôn ghi rõ đang nói về quần thể nào và thời điểm nào. Tỷ lệ gian lận của toàn bộ giao dịch trong một tháng có thể khác tỷ lệ gian lận trong nhóm giao dịch đã bị hệ thống cảnh báo.

### 1.2. Mất cân bằng tự nhiên

Giả sử quần thể có 100.000 giao dịch, trong đó 1.000 giao dịch gian lận. Prevalence gian lận là:

\[
\pi=P(Y=1)=\frac{1.000}{100.000}=1\%.
\]

Nếu tập dữ liệu được lấy đại diện cho toàn bộ giao dịch, tỷ lệ lớp dương khoảng 1% là điều mong đợi. Không cần cố làm tỷ lệ lớp thành 50/50 chỉ vì mô hình phân loại có vẻ dễ học hơn khi dữ liệu cân bằng.

### 1.3. Sai lệch lấy mẫu

Sampling bias xảy ra khi quá trình chọn đối tượng làm mẫu quan sát không đại diện cho population theo cách ảnh hưởng đến mục tiêu phân tích.

Ví dụ:
- Chỉ thu thập giao dịch đã bị rule cảnh báo nên thiếu giao dịch bình thường không bị cảnh báo.
- Khảo sát chỉ gửi cho khách hàng còn hoạt động nên bỏ qua khách hàng đã rời bỏ.
- Bộ dữ liệu lỗi thiết bị chỉ ghi nhận những máy đã được đưa đi sửa, bỏ qua máy không được kiểm tra.
- Nghiên cứu bệnh chỉ lấy người đến bệnh viện tuyến cuối, nơi bệnh nặng được đại diện quá mức.

Sampling bias không chỉ là tỷ lệ lớp khác nhau. Nó có thể làm thay đổi phân phối đặc trưng, thành phần nhóm, quan hệ X–Y hoặc khả năng quan sát nhãn.

## 2. Tách tỷ lệ lớp thật khỏi tỷ lệ lớp quan sát

### 2.1. Ký hiệu prevalence

Gọi:
- \(\pi=P(Y=1)\): prevalence của lớp dương trong population.
- \(\pi_s=P(Y=1\mid S=1)\): tỷ lệ lớp dương trong sample được chọn.
- S=1: một đối tượng được đưa vào mẫu.

Nếu cơ chế chọn mẫu phụ thuộc vào nhãn, \(\pi_s\) có thể khác \(\pi\).

### 2.2. Xác suất được chọn theo lớp

Đặt:

\[
s_1=P(S=1\mid Y=1),\qquad
s_0=P(S=1\mid Y=0).
\]

Khi đó, theo Bayes:

\[
\pi_s=
\frac{s_1\pi}
{s_1\pi+s_0(1-\pi)}.
\]

Nếu \(s_1=s_0\), tỷ lệ lớp trong mẫu kỳ vọng bằng prevalence population, miễn là các điều kiện lấy mẫu khác không gây sai lệch. Nếu \(s_1\) lớn hơn nhiều \(s_0\), lớp dương sẽ bị lấy mẫu quá mức.

### 2.3. Ví dụ case-control

Trong nghiên cứu case-control, nhà nghiên cứu có thể chủ động chọn 500 ca bệnh và 500 người không bệnh để có đủ ca bệnh phân tích. Sample có prevalence 50%, nhưng điều đó không có nghĩa prevalence của population là 50%.

Thiết kế này có thể hữu ích để học hoặc nghiên cứu mối liên hệ trong điều kiện nhất định. Tuy nhiên, xác suất dự đoán thô từ mô hình huấn luyện trên mẫu case-control thường không phản ánh trực tiếp nguy cơ tuyệt đối trong population có prevalence khác.

### 2.4. Cân bằng lớp không chứng minh dữ liệu đại diện

Một tập dữ liệu 50/50 có thể được tạo bằng:
- Lấy mẫu ngẫu nhiên từ population vốn cân bằng.
- Lấy thêm ca dương và lấy bớt ca âm theo thiết kế.
- Chỉ thu thập các ca đã được một hệ thống trước đó chọn.
- Chọn người tham gia tự nguyện, trong đó mức độ tham gia liên quan đến đặc trưng và nhãn.

Chỉ nhìn class counts không thể xác định cơ chế nào đã tạo ra mẫu. Cần xem cách dữ liệu được thu thập và định nghĩa population mục tiêu.

## 3. Mất cân bằng tự nhiên không đồng nghĩa dữ liệu kém chất lượng

### 3.1. Lớp hiếm có thể là tín hiệu đúng

Trong phát hiện gian lận, lỗi máy hiếm, sự cố an toàn hoặc bệnh hiếm, lớp dương thường chiếm tỷ lệ nhỏ trong thực tế. Nếu mô hình sẽ phục vụ population đó, giữ tỷ lệ lớp tự nhiên giúp:
- Đánh giá đúng số cảnh báo và số trường hợp bỏ sót dự kiến.
- Ước lượng precision phù hợp hơn.
- Đo expected cost theo prevalence thực tế.
- Kiểm tra calibration trên phân phối gần triển khai.

### 3.2. Accuracy có thể gây hiểu lầm

Nếu 99% mẫu là lớp âm, bộ phân loại luôn dự đoán âm có accuracy 99% nhưng recall lớp dương bằng 0. Điều này phản ánh vấn đề metric và decision rule, không tự động chứng minh sample bị sai lệch.

Khi lớp hiếm:
- Xem confusion matrix.
- Báo precision, recall và F-beta.
- Dùng PR curve/AP khi phù hợp.
- Kiểm tra balanced accuracy hoặc macro metrics.
- Đo chi phí theo số FP/FN.
- Báo số lượng mẫu dương hỗ trợ cho từng metric.

### 3.3. Không resample chỉ để tạo tỷ lệ đẹp

Đưa tỷ lệ lớp về 50/50 không phải mục tiêu độc lập. Resampling có thể giúp thuật toán học tốt hơn trong một số trường hợp, nhưng nếu dùng sai nơi hoặc đánh giá trên mẫu đã cân bằng, ta có thể tạo ước lượng không phù hợp với production.

## 4. Các dạng sai lệch lấy mẫu thường gặp

### 4.1. Coverage bias

Một phần population không có cơ hội xuất hiện trong sampling frame.

Ví dụ, khảo sát trực tuyến không bao phủ người ít sử dụng Internet. Nếu nhóm này có hành vi khác, kết quả khảo sát không đại diện cho toàn bộ population.

### 4.2. Self-selection bias

Đối tượng tự quyết định tham gia. Người có trải nghiệm rất tốt hoặc rất xấu có thể phản hồi nhiều hơn người bình thường.

Ví dụ, đánh giá sản phẩm do khách hàng tự nguyện đăng có thể thiên về người có cảm xúc mạnh.

### 4.3. Non-response bias

Một số đối tượng được chọn nhưng không phản hồi hoặc không hoàn tất quy trình gán nhãn. Nếu xác suất phản hồi liên quan đến đặc trưng hoặc nhãn, phần dữ liệu còn lại có thể bị lệch.

### 4.4. Convenience sampling

Chọn những đối tượng dễ tiếp cận thay vì lấy mẫu theo thiết kế đại diện. Ví dụ, lấy dữ liệu từ một cửa hàng hoặc một bệnh viện thuận tiện rồi suy rộng ra toàn quốc.

### 4.5. Verification/work-up bias

Chỉ những mẫu có kết quả kiểm tra xác nhận mới có nhãn. Nếu quyết định kiểm tra phụ thuộc vào score của một hệ thống trước, tập có nhãn sẽ tập trung ở vùng score cao.

Ví dụ, hệ thống chống gian lận chỉ điều tra giao dịch bị cảnh báo. Ta biết nhiều hơn về nhóm bị cảnh báo, nhưng thiếu nhãn của nhóm không bị cảnh báo. Đánh giá mô hình mới trên tập nhãn đó có thể thiên lệch vì dữ liệu xác minh không bao phủ toàn bộ giao dịch.

### 4.6. Survivorship bias

Chỉ quan sát những đối tượng còn tồn tại hoặc còn hoạt động tại thời điểm thu thập. Khách hàng đã rời bỏ, thiết bị đã hỏng hoặc doanh nghiệp đã đóng cửa có thể bị thiếu.

### 4.7. Temporal và geographic sampling bias

Dữ liệu chỉ lấy trong một mùa, giai đoạn, khu vực hoặc chi nhánh có thể không đại diện cho nơi/thời điểm triển khai. Random split không sửa được vấn đề này.

## 5. Cách chẩn đoán cơ chế chọn mẫu

### 5.1. Viết rõ population và sampling frame

Trước khi phân tích, trả lời:
1. Mô hình sẽ dự đoán cho ai hoặc đối tượng nào?
2. Phạm vi thời gian và địa lý là gì?
3. Những đối tượng nào có thể được chọn vào sample?
4. Ai bị loại khỏi dữ liệu và vì sao?
5. Nhãn được quan sát bằng cách nào?
6. Xác suất chọn hoặc xác suất phản hồi có được ghi lại không?

Nếu không xác định được population, không thể nói sample đại diện hay không.

### 5.2. So sánh sample với nguồn tham chiếu

Nếu có thống kê population đáng tin:
- So sánh prevalence theo lớp.
- So sánh phân phối các biến quan trọng.
- So sánh thành phần theo khu vực, thời gian, thiết bị hoặc nhóm nghiệp vụ.
- Kiểm tra tỷ lệ thiếu dữ liệu và tỷ lệ không có nhãn.
- Kiểm tra các biến liên quan tới khả năng được chọn vào sample.

Một khác biệt đơn lẻ không luôn là bias gây hại. Cần xem khác biệt đó có liên quan tới mục tiêu dự đoán và quần thể triển khai hay không.

### 5.3. Kiểm tra theo nhóm và theo thời gian

Bảng tổng hợp hữu ích:

| Chiều kiểm tra | Câu hỏi |
| --- | --- |
| Lớp | Prevalence sample có khác population không? |
| Nhóm | Một vùng/thiết bị/độ tuổi có bị thiếu không? |
| Thời gian | Dữ liệu có chỉ đến từ một giai đoạn đặc biệt không? |
| Nhãn | Mẫu nào có nhãn và cơ chế xác minh là gì? |
| Đầu vào | Có vùng feature space chỉ xuất hiện trong population nhưng không có trong sample? |
| Nguồn | Các kênh thu thập có tỷ lệ tham gia khác nhau không? |

### 5.4. Dự đoán khả năng được chọn

Nếu có biến S cho biết một bản ghi được đưa vào sample hay không, có thể xây dựng mô hình dự đoán S từ X. Nếu mô hình phân biệt rất tốt giữa bản ghi được chọn và không được chọn, điều đó cho thấy sample và nguồn tham chiếu khác nhau theo các biến X đã quan sát.

Đây là công cụ chẩn đoán, không phải bằng chứng đầy đủ về bias. Những biến không quan sát được vẫn có thể chi phối selection mechanism.

## 6. Phân biệt prior shift với selection bias tổng quát

### 6.1. Label-dependent sampling

Một trường hợp đặc biệt là xác suất chọn chỉ phụ thuộc vào nhãn:

\[
S\perp X\mid Y.
\]

Khi đó, sampling có thể thay đổi class prior nhưng giữ phân phối đặc trưng có điều kiện trong từng lớp:

\[
P_s(X\mid Y)=P_{pop}(X\mid Y).
\]

Đây là cấu trúc thường được giả định trong case-control sampling.

### 6.2. Selection phụ thuộc vào X

Nếu xác suất được chọn phụ thuộc vào đặc trưng ngay cả khi đã biết nhãn:

\[
P(S=1\mid X,Y)
\]

thay đổi theo X trong mỗi lớp, thì \(P_s(X\mid Y)\) cũng có thể khác \(P_{pop}(X\mid Y)\). Khi đó, chỉ sửa prior không đủ.

Ví dụ, trong lớp gian lận, chỉ các giao dịch có giá trị lớn được điều tra. Các giao dịch gian lận giá trị nhỏ bị thiếu, làm phân phối X trong lớp dương bị lệch.

### 6.3. Selection phụ thuộc vào score của mô hình cũ

Nếu nhãn chỉ được xác minh cho các trường hợp score cao, dữ liệu có nhãn sẽ tập trung quanh vùng hệ thống cũ nghi ngờ. Mô hình mới học trên dữ liệu này có thể không nhận diện được các trường hợp ngoài vùng được xác minh.

Có thể cần audit ngẫu nhiên một phần các trường hợp không bị cảnh báo, hoặc thiết kế quy trình xác minh có xác suất chọn đã biết.

## 7. Hậu quả đối với huấn luyện và đánh giá

### 7.1. Mô hình học một population khác

Nếu sample không đại diện, empirical risk trên sample có thể ưu tiên các vùng hoặc nhóm không tương ứng với population mục tiêu. Kết quả là mô hình có thể hoạt động tốt trên sample nhưng kém khi triển khai.

### 7.2. Precision và expected cost sai lệch

Precision phụ thuộc prevalence. Nếu validation được cân bằng nhân tạo trong khi production có 1% positive, precision đo trên validation 50/50 sẽ không phản ánh số cảnh báo đúng trong production.

Expected cost cũng phụ thuộc số lượng FP/FN thực tế và prevalence. Cần đánh giá trên sample đại diện hoặc áp dụng trọng số thiết kế phù hợp.

### 7.3. Calibration bị lệch

Mô hình học trên prior lớp bị thay đổi có thể tạo xác suất không khớp prevalence production. Ngay cả khi ranking tốt, xác suất tuyệt đối có thể bị lệch.

### 7.4. Metric tổng che khuất nhóm bị thiếu

Nếu một nhóm population không xuất hiện trong sample, không thể suy ra hiệu quả mô hình cho nhóm đó chỉ bằng metric tổng. Cần thu thập hoặc đánh giá thêm dữ liệu của nhóm thiếu.

## 8. Trường hợp có thể hiệu chỉnh bằng prior correction

### 8.1. Giả định

Prior correction có thể phù hợp khi:
- Sample được chọn phụ thuộc vào Y nhưng độc lập với X khi đã biết Y.
- \(P(X\mid Y)\) được giữ nguyên giữa sample và population.
- Có ước lượng prevalence population đáng tin.
- Label definition và feature measurement không thay đổi.

Nếu các giả định này không đúng, prior correction có thể làm xác suất sai hơn.

### 8.2. Công thức điều chỉnh odds

Gọi:
- \(\pi_s\): prevalence trong sample.
- \(\pi_p\): prevalence trong population.
- \(p_s=P_s(Y=1\mid X=x)\): posterior model ước lượng trên sample.
- \(p_p=P_p(Y=1\mid X=x)\): posterior mong muốn cho population.

Dưới giả định label-dependent sampling:

\[
\frac{p_p}{1-p_p}
=
\frac{p_s}{1-p_s}
\cdot
\frac{\pi_p/(1-\pi_p)}
{\pi_s/(1-\pi_s)}.
\]

Có thể viết:

\[
p_p=
\frac{r p_s}{1-p_s+r p_s},
\quad
r=\frac{\pi_p/(1-\pi_p)}{\pi_s/(1-\pi_s)}.
\]

Đây là phép điều chỉnh prior, không phải phép chữa mọi loại sampling bias. Cần kiểm tra calibration sau điều chỉnh trên dữ liệu đại diện hoặc audit độc lập.

### 8.3. Ví dụ số prior correction

Giả sử:
- Sample case-control có prevalence \(\pi_s=0,50\).
- Population có prevalence \(\pi_p=0,02\).
- Một mẫu có xác suất lớp dương trên sample \(p_s=0,80\).

Khi đó:

\[
r=\frac{0,02/0,98}{0,50/0,50}
\approx0,020408.
\]

\[
p_p=
\frac{0,020408\times0,80}
{0,20+0,020408\times0,80}
\approx0,0755.
\]

Xác suất 80% trên sample cân bằng tương ứng khoảng 7,55% trong population theo các giả định trên. Con số thay đổi mạnh vì prior population thấp hơn nhiều. Đây là lý do không nên diễn giải xác suất từ dữ liệu case-control như nguy cơ tuyệt đối nếu chưa hiệu chỉnh.

## 9. Sampling weights và inverse probability weighting

### 9.1. Ý tưởng

Nếu xác suất một đối tượng được chọn là \(e_i=P(S_i=1\mid X_i,Y_i)\) và được ước lượng đáng tin, có thể gán trọng số:

\[
w_i=\frac{1}{e_i}.
\]

Đối tượng có xác suất được chọn thấp đại diện cho nhiều đối tượng trong population hơn, nên nhận trọng số lớn hơn.

### 9.2. Weighted empirical risk

Thay vì tối thiểu hóa loss trung bình không trọng số:

\[
\hat R(\theta)=\frac{1}{n}\sum_i\ell_i(\theta),
\]

có thể dùng:

\[
\hat R_w(\theta)=
\frac{\sum_iw_i\ell_i(\theta)}
{\sum_iw_i}.
\]

Mục tiêu là đưa empirical risk gần hơn với population risk nếu cơ chế chọn mẫu và trọng số được mô hình hóa đúng.

### 9.3. Điều kiện và giới hạn

Inverse probability weighting cần:
- Xác định được biến ảnh hưởng đến selection.
- Ước lượng được xác suất chọn.
- Không có nhóm cần đại diện với xác suất chọn bằng 0.
- Trọng số không quá cực đoan hoặc có chính sách xử lý phù hợp.
- Dữ liệu và nhãn được đo nhất quán.

Nếu một nhóm hoàn toàn vắng mặt trong sample, trọng số không thể tạo ra thông tin đặc trưng và nhãn chưa từng quan sát. Đây là vấn đề positivity/overlap.

### 9.4. Trọng số quá lớn

Một vài quan sát có trọng số rất lớn có thể làm variance tăng. Có thể cần:
- Kiểm tra phân phối trọng số.
- Chuẩn hóa trọng số.
- Winsorize/truncate theo quy tắc đã định trước.
- Báo cáo effective sample size.
- Phân tích độ nhạy với các cách giới hạn trọng số.

Không tùy tiện cắt trọng số chỉ để cải thiện metric; mọi lựa chọn cần được ghi lại và đánh giá.

## 10. Xử lý mất cân bằng tự nhiên

Nếu dữ liệu đại diện và lớp thực sự hiếm, có thể thử nhiều phương pháp nhưng phải đánh giá trên prevalence tự nhiên.

### 10.1. Class weights

Gán trọng số cao hơn cho lớp hiếm trong loss:
- Giúp lỗi lớp hiếm có ảnh hưởng lớn hơn khi fit.
- Không thay đổi số lượng quan sát trong dataset.
- Có thể làm tăng false positive hoặc thay đổi calibration.
- Cần tune trên validation theo metric/chi phí.

### 10.2. Random oversampling

Lấy lặp lại mẫu lớp thiểu số trong training:
- Dễ triển khai.
- Có thể giúp thuật toán chú ý lớp hiếm.
- Có nguy cơ overfit vào những mẫu lặp lại.
- Không tạo thêm thông tin mới.

### 10.3. Random undersampling

Giảm số mẫu lớp đa số:
- Giảm chi phí huấn luyện.
- Có thể làm mất thông tin hữu ích của lớp đa số.
- Kết quả có thể dao động tùy mẫu bị loại.

### 10.4. SMOTE và synthetic sampling

SMOTE tạo mẫu tổng hợp bằng cách nội suy giữa các điểm lớp thiểu số gần nhau trong không gian đặc trưng. Nó có thể hữu ích với một số dữ liệu liên tục, nhưng:
- Không phù hợp mặc định với mọi kiểu dữ liệu.
- Có thể tạo điểm không hợp lệ về mặt nghiệp vụ.
- Có thể nối qua vùng class overlap.
- Cần xử lý biến categorical đúng cách.
- Không sửa selection bias hoặc nhóm population hoàn toàn vắng mặt.

### 10.5. Resampling chỉ trong training fold

Không resample toàn bộ dataset trước khi chia train/validation/test. Làm vậy có thể:
- Đưa bản sao hoặc điểm tổng hợp gần giống từ train sang test.
- Làm thay đổi prevalence của validation/test.
- Khiến metric không phản ánh production.

Dùng imbalanced-learn Pipeline hoặc thực hiện resampling bên trong từng training fold. Validation và test nên giữ phân phối mục tiêu tự nhiên hoặc dùng sample weights nếu có thiết kế đánh giá có trọng số.

## 11. Thiết kế train, validation và test đúng mục tiêu

### 11.1. Xác định câu hỏi đánh giá

Hai câu hỏi khác nhau cần protocol khác nhau:

- Mô hình có dự đoán tốt cho các mẫu mới từ cùng population không?
- Mô hình có tổng quát hóa sang thời gian, địa lý, nguồn hoặc nhóm chưa được lấy mẫu không?

Nếu câu hỏi là dự đoán cho cùng population, split ngẫu nhiên có stratify có thể phù hợp khi các mẫu độc lập. Nếu cần tổng quát hóa sang thời gian hoặc entity mới, dùng temporal/group split.

### 11.2. Stratification không sửa sampling bias

Stratified split giữ tỷ lệ lớp gần giống giữa các partition. Nó giúp train/validation/test không bị lệch tỷ lệ ngẫu nhiên do chia mẫu, nhưng không biến một sample thiên lệch thành sample đại diện cho population.

### 11.3. Test theo population

Test cuối cần phản ánh quần thể mục tiêu. Nếu tập test được tạo bằng case-control sampling, metric cần được hiệu chỉnh bằng prevalence hoặc sampling weights nếu các giả định phù hợp. Ghi rõ cách tính và không báo metric thô như thể nó là production metric.

### 11.4. Audit ngẫu nhiên và nhãn chưa quan sát

Khi hệ thống chỉ xác minh các mẫu score cao, nên thiết kế audit ngẫu nhiên một phần từ toàn bộ luồng, bao gồm cả nhóm score thấp. Ghi lại xác suất chọn audit để có thể hiệu chỉnh ước lượng nếu cần.

Không được coi mẫu chưa xác minh là âm. Missing label không đồng nghĩa negative label.

## 12. Thực hành scikit-learn: kiểm tra tỷ lệ lớp và pipeline

Ví dụ dưới dùng dữ liệu nhị phân với nhãn 0/1. Các biến X, y là dữ liệu đã có nhãn. Tên cột và cách chia cần điều chỉnh theo nguồn dữ liệu thực tế.

### 12.1. Kiểm tra prevalence trong sample

```python
import pandas as pd

class_counts = pd.Series(y).value_counts(dropna=False).sort_index()
class_share = pd.Series(y).value_counts(
    normalize=True,
    dropna=False,
).sort_index()

print("Class counts:")
print(class_counts)
print("Class shares:")
print(class_share)
```

Tỷ lệ trên đây là tỷ lệ sample. Chỉ có thể xem như prevalence population nếu cơ chế thu thập hỗ trợ giả định đại diện.

### 12.2. So sánh với prevalence tham chiếu

```python
population_prevalence = 0.02  # Replace with a documented population estimate.
sample_prevalence = (pd.Series(y) == 1).mean()

print("Sample prevalence:", sample_prevalence)
print("Reference population prevalence:", population_prevalence)
print("Difference:", sample_prevalence - population_prevalence)
```

Không dùng một con số prevalence giả định như dữ liệu thật. Trong dự án, lưu nguồn, thời điểm, population definition và khoảng bất định của ước lượng tham chiếu.

### 12.3. Chia dữ liệu và pipeline baseline

```python
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, average_precision_score

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)

baseline = Pipeline([
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(
        max_iter=2000,
        class_weight=None,
        random_state=42,
    )),
])

baseline.fit(X_train, y_train)
test_pred = baseline.predict(X_test)
test_prob = baseline.predict_proba(X_test)[:, 1]

print(classification_report(y_test, test_pred, zero_division=0))
print("Test average precision:", average_precision_score(y_test, test_prob))
```

Ví dụ này giả định các mẫu độc lập và test được lấy từ cùng population. Nếu có thời gian hoặc nhóm phụ thuộc, thay random split bằng temporal/group split. Nếu test được lấy theo thiết kế case-control, AP và precision thô cần được diễn giải theo thiết kế đó, không tự động xem như production values.

### 12.4. Class weights và đánh giá trên test tự nhiên

```python
weighted_model = Pipeline([
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
        random_state=42,
    )),
])

weighted_model.fit(X_train, y_train)
weighted_prob = weighted_model.predict_proba(X_test)[:, 1]

print("Weighted model AP:", average_precision_score(y_test, weighted_prob))
```

Nếu train là sample case-control nhưng test là population sample, so sánh AP có thể hữu ích cho ranking trên test population. Tuy nhiên, xác suất đầu ra của mô hình class-weighted có thể cần calibration trên dữ liệu đại diện trước khi dùng làm rủi ro tuyệt đối.

### 12.5. Sampling weights trong fit

Nhiều estimator scikit-learn hỗ trợ sample_weight trong fit. Ví dụ logistic regression:

```python
weighted_by_selection = Pipeline([
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=2000)),
])

# selection_probability must be estimated from a documented sampling design.
sample_weights = 1.0 / selection_probability

weighted_by_selection.fit(
    X_train,
    y_train,
    classifier__sample_weight=sample_weights,
)
```

Pipeline chuyển tham số tới bước classifier bằng tiền tố classifier__. Trọng số cần được căn chỉnh đúng thứ tự với X_train và y_train. Không tính selection_probability từ nhãn test hoặc dùng biến chỉ có sau thời điểm dự đoán.

Ví dụ trên áp dụng trọng số vào loss của classifier. Nếu mục tiêu còn yêu cầu các thống kê tiền xử lý như mean/variance của scaler đại diện cho population, cần dùng phép biến đổi có hỗ trợ sample weights hoặc fit preprocessing trên nguồn tham chiếu đại diện. Không nên mặc định trọng số ở classifier tự động làm cho mọi bước trong pipeline trở thành weighted.

### 12.6. Resampling trong pipeline

Nếu dùng imbalanced-learn, sampler phải nằm trong pipeline để chỉ fit/resample trên training fold:

```python
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import RandomOverSampler
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

oversampled_model = ImbPipeline([
    ("scale", StandardScaler()),
    ("sampler", RandomOverSampler(random_state=42)),
    ("classifier", LogisticRegression(max_iter=2000)),
])

oversampled_model.fit(X_train, y_train)
oversampled_prob = oversampled_model.predict_proba(X_test)[:, 1]
```

Sampler chỉ được áp dụng trong fit trên X_train. Khi dùng cross-validation, truyền toàn bộ ImbPipeline vào cross-validation để mỗi fold tự fit scaler và sampler trên training partition của fold đó. X_test không được resample.

## 13. Ví dụ số: tỷ lệ sample khác population

Giả sử một population có 100.000 hồ sơ:
- 2.000 hồ sơ thuộc lớp dương.
- 98.000 hồ sơ thuộc lớp âm.
- Prevalence population là 2%.

Một nhóm nghiên cứu tạo sample case-control gồm:
- Chọn 1.000 hồ sơ dương.
- Chọn 1.000 hồ sơ âm.

Sample có 2.000 hồ sơ và prevalence là 50%. Nếu việc chọn trong từng lớp là ngẫu nhiên và các giả định label-dependent sampling đúng, phân phối đặc trưng trong mỗi lớp có thể vẫn gần population, nhưng prior đã thay đổi.

Một mô hình cho xác suất lớp dương 0,80 trên sample. Với \(\pi_s=0,50\) và \(\pi_p=0,02\):

\[
r=\frac{0,02/(1-0,02)}{0,50/(1-0,50)}
\approx0,020408.
\]

\[
p_p=\frac{0,020408\times0,80}
{1-0,80+0,020408\times0,80}
\approx0,0755.
\]

Do đó, 80% trên sample không tương đương 80% nguy cơ trong population. Sau prior correction, xác suất ước lượng là khoảng 7,55% dưới giả định đã nêu.

Nếu trong nhóm dương, chỉ hồ sơ có giá trị thiệt hại lớn mới được chọn, thì \(P(X\mid Y=1)\) đã thay đổi. Khi đó prior correction không đủ; cần dữ liệu đại diện hơn hoặc mô hình hóa xác suất chọn theo X và Y.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi mọi class imbalance là sampling bias | Resample không cần thiết | Xác định prevalence population trước |
| Coi sample 50/50 là population 50/50 | Ước lượng sai precision và xác suất | Ghi rõ sampling design |
| Cân bằng dữ liệu trước khi chia train/test | Leakage và test prevalence giả | Split trước; resample trong training fold |
| Dùng stratify như cách sửa bias | Sample vẫn không đại diện | Kiểm tra sampling frame và nhóm thiếu |
| Chỉ xem class counts | Bỏ qua selection theo X hoặc nhóm | Phân tích selection mechanism |
| Xem nhãn chưa xác minh là âm | Label noise và verification bias | Ghi trạng thái missing label riêng |
| Prior-correct khi \(P(X\mid Y)\) thay đổi | Xác suất hiệu chỉnh sai | Kiểm tra giả định label-dependent sampling |
| Dùng inverse probability weights với xác suất chọn bằng 0 | Không đại diện được nhóm vắng mặt | Thu thập thêm mẫu; kiểm tra positivity |
| Trọng số cực đoan không được kiểm tra | Variance lớn, fit không ổn định | Báo phân phối weight và effective sample size |
| Đánh giá trên test đã oversample | Metric không phản ánh population | Giữ test tự nhiên hoặc dùng design weights |
| Chỉ báo cáo accuracy | Che khuất lớp hiếm | Báo precision, recall, PR/AP và chi phí |
| Dùng class_weight như cách sửa selection bias | Không khôi phục nhóm bị thiếu | Sửa thiết kế dữ liệu hoặc weighting phù hợp |
| Không ghi nguồn prevalence tham chiếu | Không tái lập được correction | Ghi nguồn, thời điểm và population definition |
| Không audit nhóm không được chọn | Bias tiếp tục không được phát hiện | Lấy mẫu audit có xác suất biết trước |

## 15. Bài tập thực hành

### Bài tập 1 — Mất cân bằng tự nhiên hay sampling bias?

Một hệ thống xử lý 100.000 giao dịch mỗi tháng. Trung bình có 1.000 giao dịch gian lận. Nhóm dữ liệu lấy ngẫu nhiên 10.000 giao dịch từ toàn bộ luồng và thu được khoảng 100 giao dịch gian lận.

1. Tỷ lệ lớp dương trong population là bao nhiêu?
2. Tỷ lệ trong sample là bao nhiêu?
3. Đây có phải bằng chứng sampling bias không?
4. Vì sao vẫn cần kiểm tra theo thời gian và nguồn giao dịch?

### Bài tập 2 — Case-control sampling

Population có prevalence 2%. Nhóm nghiên cứu tạo sample với 50% hồ sơ dương và 50% hồ sơ âm bằng cách lấy ngẫu nhiên trong từng lớp.

1. Tỷ lệ lớp trong sample là bao nhiêu?
2. Tỷ lệ lớp trong population là bao nhiêu?
3. Điều kiện nào giúp prior correction có thể áp dụng?
4. Vì sao không thể diễn giải trực tiếp predict_proba trên sample như xác suất production?

### Bài tập 3 — Selection theo đặc trưng

Một tập dữ liệu gian lận chỉ chứa giao dịch gian lận có giá trị lớn vì nhóm điều tra chỉ xác minh các cảnh báo giá trị cao.

1. Đây có phải chỉ là prior shift không?
2. Phân phối đặc trưng trong lớp gian lận có thể thay đổi thế nào?
3. Prior correction có đủ không?
4. Đề xuất một cách thu thập thêm dữ liệu.

### Bài tập 4 — Tính inverse probability weight

Ba đối tượng có xác suất được chọn lần lượt là 0,5; 0,2; 0,1.

1. Tính trọng số nghịch đảo xác suất cho từng đối tượng.
2. Đối tượng nào đại diện cho nhiều population member hơn?
3. Vì sao trọng số lớn làm tăng variance?

### Bài tập 5 — Resampling và leakage

Một nhóm dùng SMOTE trên toàn bộ dataset rồi mới chia train/test.

1. Vì sao kết quả test có thể lạc quan?
2. Sampler nên đặt ở đâu?
3. Test set nên giữ phân phối nào nếu mục tiêu là production?

### Bài tập 6 — Diễn giải accuracy

Population có 99% mẫu âm. Một mô hình luôn dự đoán âm và đạt accuracy 99%.

1. Mô hình có phát hiện được lớp dương không?
2. Cần xem metric nào?
3. Kết quả này có chứng minh sample bị sampling bias không?

## 16. Đáp án tự đối chiếu

**Bài 1:** Prevalence population là 1.000/100.000 = 1%. Sample có khoảng 100/10.000 = 1%. Đây phù hợp với lấy mẫu ngẫu nhiên đại diện và không phải bằng chứng sampling bias. Vẫn cần kiểm tra theo thời gian/nguồn vì sample có thể tình cờ thiếu một nhóm hoặc một giai đoạn.

**Bài 2:** Sample có prevalence 50%, population là 2%. Prior correction có thể áp dụng nếu việc chọn mẫu chỉ phụ thuộc vào nhãn, mẫu trong từng lớp đại diện cho \(P(X\mid Y)\), label definition nhất quán và prevalence population đáng tin. Predict_proba học từ sample prior nên không tự động phản ánh prior production.

**Bài 3:** Không chỉ là prior shift. Việc chỉ chọn giao dịch giá trị lớn làm thay đổi \(P(X\mid Y=1)\). Prior correction không đủ. Có thể audit ngẫu nhiên một phần giao dịch ở mọi mức giá trị, bao gồm cả score thấp, và ghi xác suất được chọn.

**Bài 4:** Trọng số lần lượt là 2; 5; 10. Đối tượng có xác suất chọn 0,1 nhận trọng số 10 và đại diện cho nhiều đối tượng hơn. Trọng số lớn làm một vài quan sát chi phối loss, tăng phương sai và làm ước lượng nhạy với nhiễu.

**Bài 5:** SMOTE tạo điểm gần với mẫu train; nếu làm trước khi chia, các điểm tổng hợp hoặc hàng xóm gần có thể xuất hiện ở cả hai partition, gây leakage. Đặt sampler trong imbalanced-learn Pipeline để nó chỉ fit/resample trong training fold. Test nên giữ prevalence tự nhiên của population mục tiêu hoặc dùng trọng số thiết kế phù hợp.

**Bài 6:** Mô hình không phát hiện lớp dương; recall lớp dương bằng 0. Cần confusion matrix, precision, recall, F-beta, PR/AP, balanced accuracy và chi phí. Accuracy 99% không chứng minh sampling bias; nó có thể phản ánh đúng prevalence tự nhiên nhưng metric không phù hợp với mục tiêu.

## 17. Ghi nhớ

Mất cân bằng lớp và sai lệch lấy mẫu là hai vấn đề khác nhau:

1. **Mất cân bằng tự nhiên:** prevalence lớp hiếm phản ánh đúng population mục tiêu.
2. **Sampling bias:** cơ chế chọn mẫu làm sample khác population theo cách ảnh hưởng tới suy luận hoặc dự đoán.
3. **Tỷ lệ sample không tự nói lên nguyên nhân:** cần hiểu sampling frame, selection mechanism và cách gán nhãn.
4. **Case-control sampling:** có thể thay đổi prior nhưng giữ \(P(X\mid Y)\) nếu lấy mẫu ngẫu nhiên trong từng lớp.
5. **Prior correction:** chỉ phù hợp khi giả định label-dependent sampling hợp lý và prevalence population đáng tin.
6. **Inverse probability weighting:** cần xác suất chọn mẫu và overlap; trọng số lớn làm variance tăng.
7. **Resampling:** có thể hỗ trợ học lớp hiếm nhưng không sửa mọi loại bias hoặc nhóm hoàn toàn vắng mặt.
8. **Validation/test:** phải phản ánh population mục tiêu; stratify không sửa selection bias.
9. **Missing label:** không đồng nghĩa nhãn âm; cần thiết kế audit để giảm verification bias.
10. **Báo cáo:** nêu rõ population, thời điểm, prevalence, sampling design, metric và cách hiệu chỉnh.

Trước khi cân bằng dữ liệu, hãy xác định tỷ lệ lớp hiếm là đặc điểm thật của population hay hệ quả của cơ chế thu thập. Chọn phương pháp xử lý sau khi hiểu nguồn gốc dữ liệu, và luôn đánh giá trên một tập phù hợp với quần thể mà mô hình sẽ phục vụ.

