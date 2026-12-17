# Đánh giá thiên lệch theo nhóm và chất lượng nhãn

Một mô hình có điểm accuracy tổng thể cao vẫn có thể hoạt động kém trên một nhóm người dùng, một vùng địa lý, một điều kiện ghi nhận hoặc một nhóm giao cắt giữa nhiều thuộc tính. Mô hình cũng có thể có vẻ thiên lệch vì nhãn tham chiếu không đồng nhất: một nhóm được gán nhãn kỹ hơn, một nhóm có nhiều trường hợp mơ hồ hơn hoặc quy trình thu thập dữ liệu đo lường outcome theo cách khác nhau.

Vì vậy, đánh giá trách nhiệm của mô hình cần xem xét đồng thời **thiên lệch theo nhóm (group bias)** và **chất lượng nhãn (label quality)**. Hai phần này liên hệ chặt chẽ: các chỉ số fairness thường được tính so với nhãn quan sát, nhưng nhãn có thể chứa sai sót khác nhau giữa các nhóm. Nếu không audit nhãn, ta có thể quy nhầm lỗi của quy trình gán nhãn cho mô hình hoặc bỏ sót một bất bình đẳng thực sự.

Bài học này trình bày cách xác định nhóm đánh giá, chọn fairness metrics, phân tích nhóm giao cắt, kiểm tra độ đại diện và chất lượng nhãn, đánh giá mức độ đồng thuận giữa annotators, ước lượng label noise và thiết kế quy trình adjudication. Bạn sẽ xây dựng một audit protocol có uncertainty intervals, kiểm soát so sánh nhiều nhóm, xem xét quyền riêng tư và chọn biện pháp giảm thiên lệch dựa trên nguyên nhân đã xác định.

Bài học thuộc chương **Trách nhiệm nghiên cứu** trong module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Không kết luận một mô hình công bằng chỉ từ metric tổng thể hoặc một chỉ số fairness. Xác định rõ nhóm, outcome, nhãn tham chiếu và bối cảnh sử dụng; kiểm tra chất lượng nhãn theo nhóm; báo uncertainty và các trade-off; ghi lại giới hạn dữ liệu cùng quyết định quản trị.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích các nguồn thiên lệch trong dữ liệu, nhãn, mô hình và triển khai.
2. Xây dựng subgroup và intersectional audit phù hợp với bối cảnh.
3. Tính selection rate, TPR, FPR, precision và các fairness gaps.
4. Phân biệt demographic parity, equal opportunity, equalized odds và calibration.
5. Giải thích vì sao các fairness criteria có thể xung đột khi base rates khác nhau.
6. Kiểm tra độ đại diện, coverage và missingness theo nhóm.
7. Đo label completeness, consistency, validity và ambiguity.
8. Đánh giá inter-annotator agreement bằng agreement rate và Cohen's kappa.
9. Phân tích label noise theo class và subgroup.
10. Thiết kế gold set, adjudication và quy trình xử lý bất đồng.
11. Ước lượng uncertainty bằng bootstrap phù hợp cấu trúc dữ liệu.
12. Kiểm soát multiple comparisons và small-group instability.
13. Phân biệt fairness gap do model với gap do nhãn tham chiếu.
14. Chọn mitigation strategy và đánh giá tác dụng phụ.
15. Viết audit report có thể tái lập, bảo vệ quyền riêng tư và hỗ trợ quyết định.

## 2. Thiên lệch trong hệ thống học sâu

Thiên lệch không chỉ xuất hiện trong thuật toán. Nó có thể hình thành ở mọi giai đoạn của vòng đời dữ liệu và mô hình.

### 2.1. Historical bias

Dữ liệu phản ánh bất bình đẳng hoặc quyết định trong quá khứ. Model học lại các mẫu lịch sử đó có thể tái tạo hoặc khuếch đại chúng, ngay cả khi pipeline huấn luyện không có lỗi kỹ thuật.

### 2.2. Representation bias

Một số nhóm, bối cảnh hoặc loại tình huống xuất hiện quá ít trong tập huấn luyện. Model không học đủ đặc trưng của những trường hợp đó và có thể tổng quát kém.

### 2.3. Measurement bias

Cách đo feature hoặc outcome khác nhau giữa các nhóm. Ví dụ, một sensor có độ chính xác khác theo môi trường sử dụng; một quy trình ghi nhận dữ liệu bỏ sót nhiều hơn ở một địa điểm.

### 2.4. Label bias

Nhãn phản ánh tiêu chí chủ quan, hướng dẫn không rõ hoặc quyết định của người gán nhãn. Nếu quy trình gán nhãn khác nhau giữa nhóm, model có thể học các khác biệt đó.

### 2.5. Aggregation bias

Một model hoặc một metric chung được áp dụng cho các nhóm có phân phối, cơ chế sinh dữ liệu hoặc nhu cầu khác nhau. Trung bình toàn cục có thể che các failure modes theo nhóm.

### 2.6. Evaluation bias

Tập test không đại diện, nhóm nhỏ không đủ mẫu, metric không phù hợp hoặc chỉ báo cáo aggregate score có thể khiến đánh giá lạc quan sai lệch.

### 2.7. Deployment bias

Cách dùng model trong thực tế khác giả định thiết kế. Một score dùng để hỗ trợ chuyên gia có thể bị biến thành quyết định tự động; threshold hoặc quy trình review cũng có thể tạo tác động khác nhau giữa nhóm.

## 3. Định nghĩa nhóm đánh giá

### 3.1. Group attribute

Nhóm có thể được xác định theo thuộc tính có ý nghĩa trong bối cảnh: tuổi, giới, ngôn ngữ, khu vực, điều kiện ghi nhận, loại thiết bị, site, domain hoặc các thuộc tính liên quan đến quy trình dữ liệu. Không mặc định mọi thuộc tính đều có ý nghĩa hoặc được phép sử dụng.

### 3.2. Nhóm được xác định trước

Chọn nhóm dựa trên câu hỏi nghiên cứu, tác động có thể xảy ra và yêu cầu quản trị trước khi xem kết quả. Việc tạo nhóm sau khi nhìn thấy gap lớn có thể hữu ích cho khám phá, nhưng cần đánh dấu là exploratory và xác nhận trên dữ liệu độc lập.

### 3.3. Reference group

Một số metrics biểu diễn chênh lệch hoặc tỷ lệ so với reference group. Chọn reference group có lý do rõ ràng và báo cả số liệu tuyệt đối của từng nhóm. Reference group không nên mặc định là nhóm có quy mô lớn nhất hoặc nhóm được xem là chuẩn.

### 3.4. Nhóm giao cắt (intersectional groups)

Một nhóm có thể là giao của nhiều thuộc tính, ví dụ ngôn ngữ × vùng × nhóm tuổi. Phân tích giao cắt có thể phát hiện bất lợi bị che bởi phân tích từng thuộc tính riêng, nhưng làm số nhóm tăng nhanh và số mẫu mỗi nhóm giảm.

### 3.5. Nhóm không rõ hoặc thiếu thuộc tính

Giữ trạng thái unknown/missing như một nhóm kiểm tra khi phù hợp. Không tự suy diễn thuộc tính nhạy cảm từ tên, ảnh, giọng nói hoặc proxy nếu không có cơ sở pháp lý, đạo đức và phương pháp được phê duyệt.

## 4. Kiểm tra độ đại diện và coverage

### 4.1. Group counts

Báo số lượng samples, số positive/negative cases và số entities độc lập theo từng nhóm. Một nhóm có nhiều windows từ cùng một người/thiết bị không tương đương nhiều observations độc lập.

### 4.2. Coverage

Đo tỷ lệ records có group attribute hợp lệ, tỷ lệ thiếu nhãn, tỷ lệ bị loại và lý do loại theo nhóm. Missingness có thể không ngẫu nhiên và tự nó là một nguồn bất bình đẳng.

### 4.3. Compare train, validation và test

So sánh phân phối nhóm, class và các biến quan trọng giữa các splits. Chênh lệch có thể là đặc tính của deployment scenario, nhưng cần được giải thích và đánh giá có chủ đích.

### 4.4. Domain/site coverage

Nếu dữ liệu đến từ nhiều bệnh viện, camera, nhà máy, ngôn ngữ hoặc nguồn, báo metrics theo site/domain. Một nhóm nhân khẩu có thể tập trung ở một site; cần phân biệt hiệu ứng nhóm với hiệu ứng site.

### 4.5. Sampling strategy

Có thể oversample nhóm ít đại diện để audit sâu, nhưng cần lưu xác suất chọn mẫu và dùng weights phù hợp khi ước lượng metric cho population. Tập audit có chủ đích không tự đại diện cho prevalence thực tế.

## 5. Các fairness metrics cơ bản

Ký hiệu A là group attribute, Y là nhãn tham chiếu, Ŷ là dự đoán nhị phân và S là score. Với mỗi nhóm a, cần báo cả sample count và confusion matrix.

### 5.1. Selection rate

\[
SR(a)=P(\hat Y=1\mid A=a).
\]

Selection rate là tỷ lệ nhóm nhận dự đoán positive hoặc được chọn. Nó không cho biết lựa chọn có đúng hay không nếu không xét Y.

### 5.2. True positive rate

\[
TPR(a)=P(\hat Y=1\mid Y=1,A=a).
\]

TPR còn gọi là sensitivity/recall. Chênh lệch TPR có thể cho thấy nhóm positive cases bị bỏ sót ở mức khác nhau.

### 5.3. False positive rate

\[
FPR(a)=P(\hat Y=1\mid Y=0,A=a).
\]

FPR đo tỷ lệ negative cases bị dự đoán positive. Trong một số ứng dụng, false positives có chi phí khác nhau giữa nhóm.

### 5.4. Precision / positive predictive value

\[
PPV(a)=P(Y=1\mid \hat Y=1,A=a).
\]

Precision phụ thuộc cả khả năng phân biệt của model và prevalence/base rate trong nhóm.

### 5.5. False negative rate và specificity

\[
FNR(a)=1-TPR(a),
\qquad
Specificity(a)=1-FPR(a).
\]

Nên báo các chỉ số cần thiết cho hậu quả của task, thay vì cố đưa tất cả metrics vào mọi bài toán.

## 6. Demographic parity và selection-rate gaps

### 6.1. Demographic parity

Một tiêu chí phổ biến yêu cầu selection rate không phụ thuộc group:

\[
P(\hat Y=1\mid A=a)
=
P(\hat Y=1\mid A=b).
\]

### 6.2. Statistical parity difference

\[
SPD(a,b)=SR(a)-SR(b).
\]

Dấu cho biết nhóm nào có selection rate cao hơn. Báo cả difference và từng selection rate để tránh mất ngữ cảnh.

### 6.3. Disparate impact ratio

\[
DIR(a,b)=\frac{SR(a)}{SR(b)}.
\]

Tỷ lệ không ổn định khi denominator gần zero. Một ngưỡng như 0,8 đôi khi được dùng như heuristic trong một số bối cảnh pháp lý/chính sách cụ thể, nhưng không phải định luật phổ quát hoặc bằng chứng đầy đủ về fairness.

### 6.4. Giới hạn của demographic parity

Nếu base rates khác nhau hoặc task có tiêu chí hợp lệ khác nhau, selection-rate parity có thể không tương ứng với equal error rates. Chỉ số này có thể hữu ích cho một câu hỏi cụ thể, nhưng không nên được chọn mà không nêu mục tiêu và giả định.

## 7. Equal opportunity và equalized odds

### 7.1. Equal opportunity

Equal opportunity yêu cầu TPR bằng nhau giữa các nhóm:

\[
TPR(a)=TPR(b).
\]

Nó tập trung vào việc những trường hợp positive thực sự có cơ hội được nhận diện tương đương.

### 7.2. Equalized odds

Equalized odds yêu cầu cả TPR và FPR bằng nhau:

\[
TPR(a)=TPR(b),
\qquad
FPR(a)=FPR(b).
\]

Đây là điều kiện mạnh hơn equal opportunity.

### 7.3. Gaps

Có thể báo:

\[
\Delta TPR=\max_a TPR(a)-\min_a TPR(a),
\]
\[
\Delta FPR=\max_a FPR(a)-\min_a FPR(a).
\]

Nếu dùng absolute difference, ghi rõ convention và nhóm được so sánh.

### 7.4. Khi nào phù hợp?

Equal opportunity có thể phù hợp khi bỏ sót positive cases là rủi ro trọng yếu. Equalized odds phù hợp khi cả false positives và false negatives đều cần được cân bằng theo yêu cầu ứng dụng. Không có metric nào thay thế phân tích hậu quả thực tế.

## 8. Predictive parity, calibration và base rates

### 8.1. Predictive parity

Predictive parity thường yêu cầu precision/PPV bằng nhau giữa nhóm:

\[
PPV(a)=PPV(b).
\]

Điều này quan tâm đến ý nghĩa của một positive prediction trong từng nhóm.

### 8.2. Calibration within groups

Một score được calibration theo nhóm nếu, với score s:

\[
P(Y=1\mid S=s,A=a)\approx s.
\]

Calibration có thể được đánh giá bằng reliability diagrams, Brier score và calibration error theo nhóm. ECE phụ thuộc binning và sample size; không nên dùng một con số ECE duy nhất như bằng chứng hoàn chỉnh.

### 8.3. Base rate

Base rate của nhóm:

\[
\pi_a=P(Y=1\mid A=a).
\]

Khi prevalence khác nhau, precision có thể khác dù TPR/FPR giống nhau. Vì vậy cần báo base rates cùng fairness metrics.

### 8.4. Các tiêu chí có thể xung đột

Trong nhiều tình huống với base rates khác nhau và classifier không hoàn hảo, không thể đồng thời đạt calibration/predictive parity và equalized error rates theo các định nghĩa thường dùng. Đây là trade-off toán học, không phải chỉ là vấn đề tuning threshold. Cần chọn tiêu chí theo mục tiêu và giải thích lựa chọn.

## 9. Fairness cho score liên tục và regression

### 9.1. Threshold-free evaluation

Với score liên tục, ROC/PR curves theo nhóm cho biết performance thay đổi theo threshold. Một threshold chung có thể tạo TPR/FPR khác nhau nếu score distributions khác.

### 9.2. Regression errors

Có thể báo MAE, RMSE, signed error, residual distributions và tỷ lệ vượt error threshold theo nhóm.

### 9.3. Calibration cho regression

Kiểm tra prediction intervals/uncertainty coverage theo nhóm. Một model có MAE tương tự nhưng interval coverage thấp ở nhóm nào đó vẫn có thể không đáng tin.

### 9.4. Ranking và retrieval

Với ranking, đánh giá Recall@k, NDCG, exposure share, position bias và relevance quality theo nhóm item/user. Selection-rate parity không thay thế các metrics đặc thù ranking.

### 9.5. Detection và segmentation

Báo AP/recall theo nhóm điều kiện, object size, domain hoặc population. Xác định đơn vị group ở image/patient/site level và tránh để nhiều objects từ cùng một image làm CI quá hẹp.

## 10. Intersectional audit

### 10.1. Vì sao cần?

Gap theo một thuộc tính tổng thể có thể che một nhóm giao cắt chịu bất lợi lớn. Ví dụ, metric theo ngôn ngữ có vẻ tương đương khi gộp tất cả tuổi, nhưng một tổ hợp ngôn ngữ-vùng cụ thể có recall thấp.

### 10.2. Thiết kế nhóm

Chọn các tổ hợp có ý nghĩa và đủ dữ liệu. Tránh tạo hàng trăm combinations chỉ để tìm một gap ngẫu nhiên.

### 10.3. Small-group instability

Nhóm ít samples có metrics dao động lớn. Báo n, positive/negative counts và confidence intervals; nếu không đủ dữ liệu, ghi insufficient evidence thay vì kết luận fairness pass.

### 10.4. Partial pooling

Trong nghiên cứu chuyên sâu, hierarchical models có thể chia sẻ thông tin giữa nhóm để ước lượng ổn định hơn. Cần công bố model assumptions và không dùng shrinkage để che failure của nhóm nhỏ.

### 10.5. Worst-group metrics

Có thể báo min group recall, max group error hoặc worst-group accuracy. Worst-group metric hữu ích nhưng nhạy với sample noise và cách định nghĩa group; luôn kèm group identity ở mức được phép, sample count và uncertainty.

## 11. Chất lượng nhãn là gì?

Chất lượng nhãn không chỉ là tỷ lệ annotators đồng ý. Một label set tốt cần đáp ứng nhiều chiều:

- **Validity:** nhãn đo đúng khái niệm/outcome được định nghĩa;
- **Consistency:** cùng quy tắc được áp dụng nhất quán;
- **Completeness:** records cần nhãn không bị thiếu một cách có hệ thống;
- **Accuracy:** nhãn phù hợp với reference/adjudication đáng tin cậy;
- **Timeliness:** nhãn phản ánh đúng thời điểm và phiên bản outcome;
- **Granularity:** taxonomy đủ rõ và phù hợp task;
- **Traceability:** biết ai/qui trình nào tạo nhãn, theo guideline/version nào.

Nhãn có thể nhất quán nhưng không hợp lệ nếu guideline định nghĩa sai construct. Ngược lại, bất đồng có thể phản ánh một khái niệm thật sự mơ hồ chứ không chỉ là annotator kém.

## 12. Label noise và các dạng sai nhãn

### 12.1. Random label noise

Nhãn bị sai ngẫu nhiên với xác suất gần như đồng nhất giữa samples/classes. Đây là giả định đơn giản, thường không đúng hoàn toàn.

### 12.2. Class-conditional noise

Xác suất nhãn quan sát bị đổi phụ thuộc class thật:

\[
T_{ij}=P(\tilde Y=j\mid Y=i).
\]

Ma trận T mô tả chuyển nhãn từ class thật i sang class quan sát j.

### 12.3. Instance-dependent noise

Xác suất sai phụ thuộc đặc trưng của sample. Các trường hợp mờ, nhiễu, hiếm hoặc nằm gần ranh giới class thường khó gán nhãn hơn.

### 12.4. Group-dependent noise

Quy trình hoặc độ khó khác nhau giữa nhóm có thể làm label error rates khác nhau. Đây là vấn đề đặc biệt quan trọng khi audit fairness.

### 12.5. Missing labels và selective labels

Một số records không có outcome vì chỉ những trường hợp được chọn mới được quan sát hoặc adjudicate. Missingness có thể phụ thuộc group, model decision hoặc quy trình con người; không thể mặc định bỏ các records này mà không bias.

## 13. Đo chất lượng nhãn theo nhóm

### 13.1. Label coverage

\[
Coverage(a)=
\frac{\text{records có nhãn hợp lệ trong nhóm a}}
{\text{tổng records thuộc nhóm a}}.
\]

Báo missing/invalid label rates theo group.

### 13.2. Error rate trên gold/adjudicated subset

Nếu có reference labels đã được kiểm tra độc lập:

\[
LabelError(a)=
\frac{\#\{\tilde y\ne y^*\text{ trong nhóm }a\}}
{\#\{\text{records gold trong nhóm }a\}}.
\]

Gold set phải được tạo theo protocol rõ và không được xem là hoàn hảo chỉ vì có tên “gold”.

### 13.3. Confusion matrix của nhãn

So sánh observed labels với adjudicated labels theo class và group. Điều này cho thấy nhãn class nào hay bị nhầm sang class nào.

### 13.4. Ambiguity rate

Ghi tỷ lệ cases cần adjudication, tỷ lệ annotators chọn “uncertain/other” và các loại bất đồng phổ biến. Ambiguity có thể tập trung ở một nhóm hoặc một domain.

### 13.5. Temporal drift của label policy

Guidelines, annotator training hoặc taxonomy thay đổi theo thời gian có thể làm label distribution drift. Lưu version guideline và audit theo thời kỳ.

## 14. Inter-annotator agreement

### 14.1. Percent agreement

Tỷ lệ annotators đưa ra cùng nhãn. Với hai annotators, có thể tính tỷ lệ trùng; với nhiều annotators, cần định nghĩa pairwise hoặc majority agreement.

### 14.2. Cohen's kappa

Với hai annotators:

\[
\kappa=\frac{p_o-p_e}{1-p_e},
\]

trong đó \(p_o\) là observed agreement và \(p_e\) là agreement kỳ vọng theo marginal label distributions.

### 14.3. Fleiss' kappa và Krippendorff's alpha

Fleiss' kappa có thể dùng cho nhiều annotators với thiết kế phù hợp; Krippendorff's alpha hỗ trợ nhiều loại dữ liệu/measurement levels và missing annotations. Chọn measure theo loại nhãn, số annotators và missingness.

### 14.4. Kappa không phải ground truth

Kappa điều chỉnh agreement kỳ vọng, nhưng có thể thấp khi prevalence lệch mạnh dù raw agreement cao. Báo cả raw agreement, class distribution, confusion matrix và metric phù hợp; không xếp hạng annotators chỉ bằng kappa.

### 14.5. Agreement theo nhóm

Tính agreement riêng theo subgroup, domain, language và label category. Nếu annotators không được phân bổ đều giữa nhóm, cần thiết kế lại assignment để không nhầm hiệu ứng annotator với hiệu ứng nhóm.

## 15. Thiết kế annotation và adjudication

### 15.1. Guideline rõ ràng

Định nghĩa unit of annotation, class definitions, inclusion/exclusion criteria, boundary cases, examples và cách xử lý uncertain. Tránh guideline chỉ nêu tên class mà không mô tả quy tắc quyết định.

### 15.2. Annotator calibration

Trước khi gán nhãn chính thức, dùng practice set, feedback và discussion để kiểm tra cách hiểu guideline. Theo dõi drift trong quá trình annotation.

### 15.3. Independent annotation

Với subset quan trọng, yêu cầu nhiều annotators gán nhãn độc lập trước khi xem kết quả của nhau. Điều này giảm anchoring và cho phép đo bất đồng thực chất.

### 15.4. Adjudication

Một chuyên gia hoặc panel xem các trường hợp bất đồng theo guideline đã version hóa. Ghi nhãn cuối, lý do, mức độ chắc chắn và trường hợp guideline cần cập nhật.

### 15.5. Không ép consensus giả tạo

Nếu khái niệm vốn mơ hồ hoặc phụ thuộc bối cảnh, giữ nhãn uncertain/distributional hoặc cho phép nhiều nhãn có thể đúng. Ép một nhãn duy nhất có thể che bản chất của task.

### 15.6. Blind review

Annotators không nên thấy model prediction/group labels nếu thông tin đó có thể gây bias và không cần thiết cho task. Nếu group context cần thiết để diễn giải label, phải nêu rõ lý do và kiểm soát.

## 16. Gold set và quality control

### 16.1. Gold set

Tập mẫu được adjudicate theo quy trình chặt, có coverage nhiều classes, nhóm, domains và edge cases. Gold set cần được version hóa và tái kiểm tra khi guideline thay đổi.

### 16.2. Hidden control items

Đưa một số control items có đáp án đã adjudicate vào batch annotation để theo dõi chất lượng theo thời gian. Không dùng quá nhiều control items đến mức annotators đoán ra hoặc học thuộc.

### 16.3. Sampling for review

Review ngẫu nhiên một phần records và review bổ sung các strata có rủi ro cao: class hiếm, subgroup nhỏ, low-confidence, disagreement và data source mới. Lưu xác suất chọn để điều chỉnh ước lượng population-level.

### 16.4. Annotator drift

Theo dõi agreement với gold set theo batch/time. Nếu giảm, tạm dừng, hiệu chỉnh guideline và đánh giá lại records bị ảnh hưởng.

### 16.5. Quality gates

Đặt ngưỡng coverage, gold accuracy, disagreement và adjudication rate phù hợp task. Không áp một threshold chung cho mọi domain hoặc label complexity.

## 17. Phân biệt model error với label error

### 17.1. Observed error

Model error tính trên observed labels có thể gồm cả model mistakes và label mistakes:

\[
ObservedError \ne TrueModelError
\]

nếu observed labels không hoàn hảo.

### 17.2. Audit subset

Chọn subset đại diện và adjudicate độc lập. So sánh model predictions với cả observed labels và adjudicated labels.

### 17.3. Error decomposition

Phân loại disagreements thành:
- Model sai theo adjudicated reference;
- Observed label sai;
- Guideline ambiguous;
- Input thiếu thông tin;
- Model và annotators cùng bất đồng với expert;
- Không thể xác định outcome đáng tin.

### 17.4. Group-wise label error

Nếu label error rate khác nhau theo group, fairness metrics dựa trên observed labels có thể bị lệch. Báo cả observed-label audit và adjudicated-subset results, kèm uncertainty.

### 17.5. Không tự sửa toàn bộ labels bằng model

Dùng model prediction để tự động thay nhãn có thể làm model tự xác nhận bias của chính nó. Human review và independent evidence cần thiết cho label correction.

## 18. Label noise transition và ước lượng

### 18.1. Transition matrix

Với trusted labels và observed labels, ước lượng:

\[
\hat T_{ij}=
\frac{\#\{Y=i,\tilde Y=j\}}
{\#\{Y=i\}}.
\]

Mỗi hàng biểu diễn phân phối observed label khi true label là i.

### 18.2. Ước lượng theo nhóm

Ước lượng \(\hat T^{(a)}\) riêng theo group để phát hiện class confusions khác nhau. Cần đủ adjudicated examples cho từng class/group.

### 18.3. Giới hạn của ước lượng

Nếu gold subset nhỏ, transition estimates có variance cao. Nếu adjudication cũng sai hoặc sample selection biased, matrix không đại diện noise trong population.

### 18.4. Noise correction

Có phương pháp loss correction, bootstrapping, confident learning và robust losses, nhưng không có phương pháp nào tự sửa mọi label noise. Trước khi áp dụng, xác minh noise assumptions và đánh giá trên trusted test subset.

## 19. Tác động của label quality đến fairness metrics

### 19.1. TPR/FPR bị ảnh hưởng

Nếu positive labels bị bỏ sót nhiều hơn ở một nhóm, denominator và membership của Y=1/Y=0 thay đổi; TPR/FPR đo theo observed labels có thể sai lệch.

### 19.2. PPV và base rates

Sai nhãn làm observed prevalence khác true prevalence, kéo theo PPV và calibration estimates sai.

### 19.3. Differential label noise

Noise giống nhau toàn cục vẫn có thể gây tác động khác nếu class distributions khác nhau. Noise khác nhau theo group càng làm so sánh fairness khó diễn giải.

### 19.4. Sensitivity analysis

Tính metrics trên observed labels và adjudicated subset; có thể mô phỏng plausible label flips theo noise estimates để xem fairness conclusions thay đổi thế nào. Nêu rõ đây là sensitivity analysis, không phải khôi phục ground truth tuyệt đối.

### 19.5. Kết luận có điều kiện

Nếu label quality không đủ để phân biệt model gap với label gap, báo kết quả là inconclusive và ưu tiên cải thiện annotation/audit. Không gắn nhãn “fair” hoặc “unfair” vượt quá bằng chứng.

## 20. Giảm thiên lệch: chọn biện pháp theo nguyên nhân

### 20.1. Data collection

Thu thập thêm dữ liệu đại diện cho nhóm/domain thiếu coverage, cải thiện thiết bị/measurement và chuẩn hóa protocol. Chỉ tăng số lượng mà không cải thiện chất lượng/coverage có thể không giải quyết nguyên nhân.

### 20.2. Resampling và reweighting

Oversampling/undersampling hoặc sample weights có thể thay đổi ảnh hưởng của các nhóm trong training. Cần tránh overfit nhóm nhỏ, theo dõi calibration và đánh giá trên population distribution thật.

### 20.3. Loss constraints và regularization

Có thể thêm group-aware objectives hoặc regularization cho disparity metrics. Một số fairness metrics không khả vi hoặc phụ thuộc threshold; cần surrogate phù hợp và kiểm tra trade-off.

### 20.4. Representation learning

Adversarial debiasing hoặc representation constraints cố giảm thông tin về sensitive attribute trong embedding. Không bảo đảm fairness vì proxy features vẫn có thể mã hóa thông tin tương tự và utility có thể giảm.

### 20.5. Threshold/post-processing

Có thể chọn thresholds khác nhau theo nhóm để đạt một mục tiêu error-rate cụ thể. Việc sử dụng sensitive attributes trong quyết định có thể bị hạn chế pháp lý/chính sách và có tác động thực tế; cần review governance trước khi triển khai.

### 20.6. Cải thiện nhãn

Làm rõ guideline, thêm annotators có chuyên môn, adjudicate strata có label noise cao và cập nhật taxonomy. Đây thường là biện pháp cần thiết trước khi điều chỉnh model.

### 20.7. Không tối ưu một metric đơn lẻ

Mitigation có thể cải thiện một gap nhưng làm giảm overall utility, calibration hoặc nhóm khác. Đánh giá lại toàn bộ metric set và constraints sau mỗi can thiệp.

## 21. Fairness, causal context và giới hạn diễn giải

### 21.1. Correlation không phải causation

Một group gap không tự chứng minh model dùng trực tiếp sensitive attribute hoặc có quan hệ nhân quả. Proxy variables, sampling, measurement và historical processes có thể tạo gap.

### 21.2. Causal fairness

Các định nghĩa causal fairness dựa trên causal graph và giả định về đường tác động được phép/không được phép. Không thể suy ra chỉ từ confusion matrix; cần nêu causal assumptions và domain expertise.

### 21.3. Legitimate task context

Một số feature có thể liên quan hợp lệ đến outcome, nhưng việc dùng chúng vẫn cần xem mục đích, tác động và quy định. “Có tương quan với outcome” không đủ để kết luận feature được phép sử dụng.

### 21.4. Human decision process

Model score chỉ là một phần của hệ thống. Threshold, override, human review, queue priority và appeal process có thể tạo tác động khác nhau. Audit nên bao gồm workflow cuối cùng.

## 22. Uncertainty, bootstrap và multiple comparisons

### 22.1. Confidence intervals

Báo confidence intervals cho group metrics và gaps. Với tỷ lệ nhỏ hoặc số positive cases ít, interval có thể rất rộng.

### 22.2. Bootstrap theo unit độc lập

Nếu nhiều records thuộc cùng một người, thiết bị, site hoặc session, resample theo cluster/entity thay vì từng row. Row bootstrap trong dữ liệu phụ thuộc có thể tạo CI quá hẹp.

### 22.3. Paired bootstrap

Khi so hai models trên cùng samples, resample cùng sample IDs cho cả hai để giữ paired structure và ước lượng chênh lệch trực tiếp.

### 22.4. Multiple comparisons

Audit nhiều nhóm, intersectional combinations và metrics làm tăng xác suất phát hiện gap ngẫu nhiên. Xác định primary metrics/groups trước; dùng correction như Holm hoặc false discovery rate cho exploratory comparisons khi phù hợp.

### 22.5. Practical significance

Một gap rất nhỏ có thể có CI hẹp nhưng không quan trọng về mặt vận hành; một gap lớn với CI rộng cần thêm dữ liệu. Báo magnitude, uncertainty và hậu quả thực tế.

### 22.6. Suppression cho nhóm nhỏ

Không công bố cell counts hoặc metric quá chi tiết nếu có thể nhận diện cá nhân hoặc vi phạm chính sách. Có thể gộp báo cáo, suppress cells hoặc dùng secure review; nhưng không được để suppression biến thành cách che failure trong quy trình nội bộ.

## 23. Python — tính subgroup metrics cho binary classification

Ví dụ dùng pandas và scikit-learn. DataFrame có các cột y_true, y_pred và group. Hàm trả về counts và metrics; nhóm thiếu positive/negative support sẽ có giá trị metric tương ứng là NaN thay vì chia cho zero.

~~~python
import numpy as np
import pandas as pd

def subgroup_binary_metrics(
    frame,
    group_col,
    y_true_col="y_true",
    y_pred_col="y_pred",
    positive_label=1,
):
    rows = []

    for group_value, part in frame.groupby(group_col, dropna=False):
        y_true = (part[y_true_col] == positive_label).to_numpy()
        y_pred = (part[y_pred_col] == positive_label).to_numpy()

        tp = int(np.sum(y_true & y_pred))
        fp = int(np.sum(~y_true & y_pred))
        tn = int(np.sum(~y_true & ~y_pred))
        fn = int(np.sum(y_true & ~y_pred))

        def safe_divide(numerator, denominator):
            return (
                float(numerator / denominator)
                if denominator > 0
                else np.nan
            )

        rows.append({
            "group": str(group_value),
            "n": len(part),
            "positive_support": int(y_true.sum()),
            "negative_support": int((~y_true).sum()),
            "selection_rate": safe_divide(tp + fp, len(part)),
            "tpr": safe_divide(tp, tp + fn),
            "fpr": safe_divide(fp, fp + tn),
            "precision": safe_divide(tp, tp + fp),
            "accuracy": safe_divide(tp + tn, len(part)),
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
        })

    return pd.DataFrame(rows)
~~~

Không diễn giải metric NaN thành zero. Trước khi so sánh, kiểm tra positive/negative supports và xác định nhóm có đủ mẫu cho mục tiêu suy luận.

## 24. Python — tính fairness gaps và kiểm tra label coverage

~~~python
def summarize_group_gaps(metrics, metric_columns=("selection_rate", "tpr", "fpr", "precision")):
    summary = {}

    for column in metric_columns:
        values = metrics[column].dropna()
        if len(values) < 2:
            summary[column] = {
                "gap": np.nan,
                "min": np.nan,
                "max": np.nan,
            }
            continue

        summary[column] = {
            "gap": float(values.max() - values.min()),
            "min": float(values.min()),
            "max": float(values.max()),
        }

    return summary


def label_coverage_by_group(
    frame,
    group_col,
    label_col="label",
    valid_labels=None,
):
    result = frame[[group_col, label_col]].copy()

    if valid_labels is None:
        valid = result[label_col].notna()
    else:
        valid = result[label_col].isin(valid_labels)

    result["_valid_label"] = valid.astype(float)

    return (
        result.groupby(group_col, dropna=False)["_valid_label"]
        .agg(["count", "sum", "mean"])
        .rename(columns={
            "count": "records",
            "sum": "valid_labels",
            "mean": "coverage",
        })
        .reset_index()
    )
~~~

Gap max-min dễ đọc nhưng không thể hiện nhóm nào tạo gap; kết hợp với bảng subgroup metrics và reference-group differences. Nếu group values nhạy cảm, chỉ xử lý trong môi trường được phép và giới hạn quyền truy cập.

## 25. Python — agreement và label audit

Ví dụ sau minh họa pairwise Cohen's kappa cho hai annotators và accuracy trên adjudicated gold subset. Các dòng thiếu nhãn được loại khỏi phép tính pairwise; cần báo coverage trước khi diễn giải.

~~~python
import numpy as np
from sklearn.metrics import cohen_kappa_score, confusion_matrix

def two_annotator_audit(
    labels,
    annotator_a="annotator_a",
    annotator_b="annotator_b",
    gold_col=None,
):
    pair = labels[[annotator_a, annotator_b]].dropna()

    report = {
        "paired_count": int(len(pair)),
        "pair_coverage": float(len(pair) / max(len(labels), 1)),
        "raw_agreement": (
            float((pair[annotator_a] == pair[annotator_b]).mean())
            if len(pair) else np.nan
        ),
        "cohen_kappa": (
            float(cohen_kappa_score(
                pair[annotator_a],
                pair[annotator_b],
            ))
            if len(pair) else np.nan
        ),
    }

    if gold_col is not None:
        for annotator in (annotator_a, annotator_b):
            audited = labels[[annotator, gold_col]].dropna()
            report[f"{annotator}_gold_count"] = int(len(audited))
            report[f"{annotator}_gold_agreement"] = (
                float((audited[annotator] == audited[gold_col]).mean())
                if len(audited) else np.nan
            )
            report[f"{annotator}_gold_confusion"] = (
                confusion_matrix(
                    audited[gold_col],
                    audited[annotator],
                ).tolist()
                if len(audited) else []
            )

    return report
~~~

Cohen's kappa phù hợp cho hai annotators và nominal labels; với ordinal labels cần cân nhắc weighted kappa. Với nhiều annotators hoặc missing patterns phức tạp, chọn Fleiss' kappa/Krippendorff's alpha hoặc model annotator-specific. Gold agreement không thay thế expert review về validity.

## 26. Python — bootstrap confidence interval cho group gap

Ví dụ sau bootstrap theo rows để minh họa cấu trúc tính toán cho dữ liệu độc lập. Nếu dữ liệu có nhiều records trên cùng entity/site/session, phải thay bằng cluster bootstrap theo unit độc lập.

~~~python
def bootstrap_tpr_gap(
    frame,
    group_col,
    y_true_col="y_true",
    y_pred_col="y_pred",
    positive_label=1,
    n_bootstrap=2000,
    random_state=7,
):
    rng = np.random.default_rng(random_state)
    groups = list(frame[group_col].dropna().unique())

    if len(groups) < 2:
        raise ValueError("At least two observed groups are required")

    def compute_gap(sample):
        metrics = subgroup_binary_metrics(
            sample,
            group_col=group_col,
            y_true_col=y_true_col,
            y_pred_col=y_pred_col,
            positive_label=positive_label,
        )
        values = metrics["tpr"].dropna()
        if len(values) < 2:
            return np.nan
        return float(values.max() - values.min())

    observed = compute_gap(frame)
    estimates = []

    for _ in range(n_bootstrap):
        indices = rng.integers(0, len(frame), size=len(frame))
        sampled = frame.iloc[indices]
        estimates.append(compute_gap(sampled))

    valid = np.asarray(estimates, dtype=float)
    valid = valid[np.isfinite(valid)]

    if len(valid) < max(100, n_bootstrap // 2):
        interval = (np.nan, np.nan)
    else:
        interval = tuple(np.quantile(valid, [0.025, 0.975]).tolist())

    return {
        "observed_gap": observed,
        "ci_95": interval,
        "valid_bootstrap_replicates": int(len(valid)),
        "requested_replicates": int(n_bootstrap),
    }
~~~

Đây là CI percentile minh họa, chưa điều chỉnh multiple comparisons và có thể không ổn định khi group/class support nhỏ. Với paired model comparison, bootstrap cùng row/entity IDs cho cả hai models; với cluster data, resample clusters.

## 27. Quy trình audit tổng thể

Một audit có thể tổ chức theo các bước:

1. Xác định task, intended use, decision boundary và hậu quả của từng loại lỗi;
2. Chọn group attributes, reference groups và intersectional groups trước khi xem kết quả chính;
3. Kiểm tra data coverage, sample counts, missingness và train/test representation;
4. Audit label guideline, annotator agreement và gold/adjudicated subset;
5. Đánh giá model quality tổng thể và theo từng nhóm;
6. Tính fairness metrics phù hợp với task và base rates;
7. Ước lượng confidence intervals, xử lý multiple comparisons và small groups;
8. Phân tích sensitivity với label noise và reference-label uncertainty;
9. Xác định nguyên nhân có bằng chứng: data, measurement, labels, model hay workflow;
10. Thử mitigation có kiểm soát và benchmark lại trên protocol cố định;
11. Ghi quyết định, residual risks, owner và trigger re-audit.

Không cần dùng mọi metric cho mọi ứng dụng. Chọn metric theo harm model và intended use, nhưng phải công bố lý do lựa chọn và các giới hạn không đo được.

## 28. Theo dõi sau triển khai và model governance

### 28.1. Group-aware monitoring

Theo dõi data coverage, input distribution, prediction rate, error/quality metrics và label delay theo nhóm khi có ground truth hợp lệ. Chỉ monitor metric có thể đo đáng tin cậy.

### 28.2. Delayed outcomes

Một số nhãn chỉ xuất hiện sau nhiều ngày/tháng. Báo độ trễ nhãn và tránh so nhóm có follow-up window khác nhau.

### 28.3. Drift

Theo dõi thay đổi group proportions, feature distributions, base rates, label policy và annotator process. Drift có thể làm fairness metrics thay đổi dù model weights không đổi.

### 28.4. Human review và appeal

Ghi cách con người override model, tỷ lệ appeal, kết quả review và thời gian xử lý theo nhóm. Human-in-the-loop không tự động bảo đảm fairness; quy trình review cũng cần audit.

### 28.5. Re-audit triggers

Đặt trigger khi thay model, threshold, data source, guideline, deployment domain, group coverage hoặc khi metric vượt ngưỡng đã thống nhất. Lưu model/data version để so sánh.

## 29. Các lỗi thường gặp

1. **Chỉ báo cáo accuracy tổng thể:** che nhóm có error rate cao.
2. **Chọn fairness metric không theo task:** một metric không trả lời mọi câu hỏi công bằng.
3. **Không báo base rates:** khó diễn giải PPV và trade-offs.
4. **Dùng reference group mặc định:** tạo chuẩn so sánh không có lý do.
5. **Bỏ qua intersectionality:** nhóm giao cắt có thể chịu gap bị che.
6. **Kết luận từ nhóm rất nhỏ:** metrics có thể dao động mạnh.
7. **Không báo missing group attributes:** coverage thiếu có thể tạo bias.
8. **Suy diễn sensitive attributes tùy tiện:** tạo rủi ro quyền riêng tư và sai phân loại.
9. **Coi observed labels là ground truth:** không nhận diện label noise.
10. **Dùng annotator agreement làm accuracy:** đồng thuận không chứng minh validity.
11. **Chỉ báo kappa:** bỏ qua prevalence, raw agreement và class distribution.
12. **Ép consensus cho trường hợp mơ hồ:** làm mất thông tin bất định.
13. **Dùng gold set nhỏ/không đại diện:** ước lượng label error không đáng tin.
14. **Không audit label quality theo nhóm:** bỏ qua differential label noise.
15. **Dùng model để tự sửa labels hàng loạt:** có thể củng cố bias của model.
16. **Bootstrap từng row khi dữ liệu có cluster:** CI quá hẹp.
17. **Thử quá nhiều nhóm rồi chỉ báo gap lớn nhất:** multiple-comparison bias.
18. **Dùng mitigation mà không đo tác dụng phụ:** cải thiện một metric có thể làm hại metric khác.
19. **Nhầm correlation với causal discrimination:** cần giả định và phân tích causal riêng.
20. **Không audit workflow deployment:** threshold, queue và human review cũng tạo tác động.
21. **Không version hóa guideline và data:** khó truy nguyên thay đổi nhãn.
22. **Không đặt trigger re-audit:** fairness có thể suy giảm sau deployment.

## 30. Bài tập thực hành

### Bài 1 — Selection rate và demographic parity

Hai nhóm A và B có selection rates lần lượt là 0,62 và 0,48.

1. Tính statistical parity difference theo A trừ B.
2. Tính disparate impact ratio A/B.
3. Hai con số này cho biết điều gì và chưa cho biết điều gì?

### Bài 2 — Equal opportunity và equalized odds

Một model có:
- Group A: TPR = 0,90; FPR = 0,12;
- Group B: TPR = 0,78; FPR = 0,08.

1. Tính TPR gap và FPR gap theo absolute difference.
2. Nhóm nào có false negative rate cao hơn?
3. Model có đạt equal opportunity hoặc equalized odds chính xác không?

### Bài 3 — Base rate và predictive parity

Hai nhóm có base rates khác nhau nhưng TPR/FPR bằng nhau.

1. Vì sao PPV có thể khác nhau?
2. Vì sao không nên kết luận chỉ từ PPV gap?
3. Cần báo thêm những metric nào?

### Bài 4 — Intersectional groups

Một audit theo giới và vùng cho thấy không có gap lớn khi phân tích riêng từng thuộc tính, nhưng nhóm giao cắt có recall thấp.

1. Vì sao aggregate metrics che được gap này?
2. Cần kiểm tra sample counts và confidence intervals ra sao?
3. Khi nào nên ghi insufficient evidence?

### Bài 5 — Label noise

Một gold subset có 200 records thuộc group A với 20 observed labels sai; group B có 100 records với 18 observed labels sai.

1. Tính label error rate từng nhóm.
2. Chênh lệch là bao nhiêu điểm phần trăm?
3. Vì sao cần kiểm tra cách chọn gold subset trước khi kết luận?

### Bài 6 — Annotator agreement

Hai annotators có raw agreement 92%, nhưng Cohen's kappa chỉ 0,35.

1. Điều gì có thể giải thích chênh lệch?
2. Nên báo thêm thông tin gì?
3. Kappa thấp có chứng minh annotator không đủ năng lực không?

### Bài 7 — Model error hay label error?

Một nhóm có observed-label recall thấp hơn nhóm khác. Trên adjudicated subset, recall gap giảm đáng kể.

1. Điều này gợi ý vấn đề gì?
2. Có thể kết luận model hoàn toàn không có disparity không?
3. Đề xuất bước audit tiếp theo.

### Bài 8 — Thiết kế audit

Thiết kế audit cho một classifier ảnh hoặc văn bản có hai group attributes. Nêu group/intersectional definitions, representation audit, label adjudication, subgroup metrics, uncertainty, multiple comparisons, privacy controls, mitigation và monitoring triggers.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** SPD \(=0,62-0,48=0,14\). DIR \(=0,62/0,48\approx1,292\). A có selection rate cao hơn B trong sample này. Không thể kết luận selection nào đúng, error rates ra sao hoặc có discrimination nhân quả hay không nếu chưa xem labels, base rates, context và sampling.

**Bài 2.** TPR gap \(=0,90-0,78=0,12\); FPR gap \(=0,12-0,08=0,04\). FNR A = 0,10; FNR B = 0,22 nên B có false negative rate cao hơn. Không đạt equal opportunity vì TPR khác nhau; không đạt equalized odds vì cả TPR và FPR đều khác.

**Bài 3.** PPV phụ thuộc prevalence cùng TPR/FPR; base rates khác nhau có thể làm PPV khác dù error rates bằng nhau. PPV gap một mình không chỉ ra nguyên nhân hay toàn bộ harm. Báo base rates, TPR, FPR, calibration, sample counts và uncertainty.

**Bài 4.** Khi gộp, các subgroup có thể bù trừ hoặc nhóm lớn chi phối trung bình. Báo n, positive/negative support và cluster-aware CI cho từng intersectional group. Ghi insufficient evidence khi support quá ít hoặc interval quá rộng để đưa ra kết luận có ích.

**Bài 5.** A: \(20/200=10\%\). B: \(18/100=18\%\). Chênh lệch B-A = 8 điểm phần trăm. Cần kiểm tra sampling frame, adjudication quality, group coverage, class mix và selection probabilities; nếu gold subset không đại diện, rates không ước lượng trực tiếp population noise.

**Bài 6.** Khi prevalence lệch mạnh, expected agreement theo marginal distributions cao nên kappa có thể thấp dù raw agreement cao. Báo confusion matrix, class prevalence, per-class agreement, sample count và adjudication results. Kappa thấp là tín hiệu cần điều tra, không tự chứng minh annotator thiếu năng lực.

**Bài 7.** Label noise/differential label quality có thể đóng góp vào observed recall gap. Không thể kết luận model không disparity vì adjudicated subset có thể nhỏ hoặc không đại diện và gap có thể còn lại. Mở rộng audit subset theo strata, báo CI, kiểm tra label transition theo nhóm và phân tích lỗi còn lại.

**Bài 8.** Định nghĩa group/intersectional attributes trước; kiểm tra coverage, counts, split và missingness; lấy gold subset độc lập, double annotation và adjudication; đo selection rate, TPR/FPR, PPV/calibration cùng task metrics; bootstrap theo entity/site, điều chỉnh multiple comparisons; bảo vệ sensitive attributes và suppress public small cells; chọn mitigation theo nguyên nhân, đánh giá lại quality/cost/calibration; monitor drift và đặt re-audit triggers. Giữ test set độc lập.

</details>

## 31. Checklist đánh giá thiên lệch theo nhóm và chất lượng nhãn

**Phạm vi và dữ liệu**

- [ ] Xác định intended use, harm model và task outcome.
- [ ] Chọn group/reference/intersectional groups có lý do.
- [ ] Báo group counts, positive/negative support và independent entities.
- [ ] Kiểm tra coverage, missingness, train/test representation và site/domain.
- [ ] Ghi sampling probabilities và weighting nếu audit sample được oversample.

**Fairness metrics**

- [ ] Báo confusion matrix và task quality theo nhóm.
- [ ] Chọn metrics phù hợp: selection rate, TPR/FPR, PPV, calibration hoặc task-specific metrics.
- [ ] Báo base rates và reference group.
- [ ] Phân tích intersectional groups và worst-group outcomes.
- [ ] Ghi trade-offs và giới hạn của fairness criteria.

**Label quality**

- [ ] Version hóa guideline và taxonomy.
- [ ] Đo label coverage, ambiguity và error rates theo nhóm.
- [ ] Double annotate subset phù hợp.
- [ ] Báo raw agreement và agreement statistic thích hợp.
- [ ] Có gold/adjudicated subset với sampling protocol rõ.
- [ ] Kiểm tra differential label noise và annotator drift.
- [ ] Phân biệt model errors với label errors.

**Thống kê và governance**

- [ ] Báo confidence intervals và sample counts.
- [ ] Bootstrap theo entity/cluster khi dữ liệu phụ thuộc.
- [ ] Kiểm soát multiple comparisons.
- [ ] Bảo vệ sensitive attributes và small-group information.
- [ ] Ghi assumptions, residual risks và mitigation side effects.
- [ ] Có monitoring và re-audit triggers.

Đánh giá thiên lệch theo nhóm chỉ có ý nghĩa khi nhóm được định nghĩa rõ, dữ liệu đủ đại diện và nhãn tham chiếu đủ đáng tin. Fairness metrics trả lời các câu hỏi khác nhau và có thể xung đột khi base rates khác nhau; không có một ngưỡng duy nhất chứng minh mọi hệ thống công bằng. Audit chất lượng nhãn giúp tách lỗi của model khỏi lỗi đo lường/gán nhãn, còn confidence intervals và kiểm soát multiple comparisons giúp tránh kết luận quá mức. Trong **AI_DEEP_LEARNING**, một báo cáo có trách nhiệm cần công bố metric, nhóm, nhãn, uncertainty, trade-offs, giới hạn quyền riêng tư và kế hoạch giám sát sau triển khai.

