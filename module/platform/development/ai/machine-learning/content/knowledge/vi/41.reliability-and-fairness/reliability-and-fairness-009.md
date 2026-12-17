# Giảm thiên lệch bằng can thiệp dữ liệu, huấn luyện hoặc quyết định

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các nguồn thiên lệch từ thu thập dữ liệu đến triển khai mô hình.
2. Phân biệt fairness metric ở cấp nhóm và ở cấp cá nhân.
3. Chọn tiêu chí công bằng phù hợp với quyết định, nhóm chịu ảnh hưởng và loại rủi ro.
4. Thiết kế can thiệp ở dữ liệu, hàm mục tiêu huấn luyện hoặc chính sách ra quyết định.
5. Sử dụng sampling và reweighting mà không làm rò rỉ thông tin giữa các tập.
6. Giải thích các đánh đổi giữa fairness, utility, calibration và chi phí vận hành.
7. Đánh giá cả nhóm riêng lẻ và nhóm giao thoa (intersectional groups).
8. So sánh baseline với can thiệp trên cùng điều kiện và tập đánh giá độc lập.
9. Kiểm tra các hệ quả ngoài dự kiến như feedback loop và chuyển dịch rủi ro.
10. Lập kế hoạch giám sát fairness sau khi triển khai.

Bài thuộc chương **Độ tin cậy và công bằng** của module **AI_MACHINE_LEARNING**. Một mô hình có thể đạt metric tổng thể tốt nhưng tạo ra tỷ lệ từ chối, bỏ sót hoặc phân bổ cơ hội khác nhau giữa các nhóm. Giảm thiên lệch không chỉ là bỏ một feature nhạy cảm khỏi bảng dữ liệu. Thiên lệch có thể đã xuất hiện trong cách thu thập mẫu, định nghĩa nhãn, đo lường feature, tối ưu loss hoặc chọn threshold. Bài này trình bày cách chẩn đoán nguồn rủi ro và chọn can thiệp phù hợp ở ba vị trí: dữ liệu, huấn luyện và quyết định.

## 1. Thiên lệch trong hệ thống học máy là gì?

Trong bài học này, thiên lệch (bias) là một dạng sai lệch có hệ thống khiến mô hình hoặc quyết định của hệ thống tạo ra kết quả không phù hợp, không công bằng hoặc bất lợi một cách lặp lại đối với một số nhóm hay hoàn cảnh.

Thiên lệch có thể xuất hiện khi:

- Dữ liệu huấn luyện không đại diện cho quần thể triển khai.
- Nhãn phản ánh quyết định lịch sử vốn đã có thiên lệch.
- Một feature đo lường khác nhau giữa các nhóm.
- Mô hình tối ưu metric tổng thể và bỏ qua nhóm nhỏ.
- Threshold tạo tỷ lệ sai khác nhau giữa các nhóm.
- Quy trình sử dụng kết quả mô hình tạo feedback loop.

Không phải mọi khác biệt giữa các nhóm đều tự động chứng minh có phân biệt đối xử. Cần xác định quyết định đang được hỗ trợ, tác động thực tế, nhóm liên quan, mục tiêu công bằng và bối cảnh pháp lý/nghiệp vụ.

## 2. Mô tả bài toán bằng các biến

Ký hiệu:

- \(X\): feature đầu vào.
- \(A\): thuộc tính nhóm cần kiểm tra (sensitive hoặc protected attribute).
- \(Y\): outcome/nhãn thực tế theo định nghĩa của bài toán.
- \(S=f(X)\): score hoặc xác suất do mô hình tạo ra.
- \(\hat Y\): quyết định sau threshold hoặc policy.

Ví dụ trong bài toán xét duyệt hồ sơ:

- \(A\): nhóm tuổi hoặc nhóm địa lý được phép sử dụng trong audit.
- \(Y\): outcome được định nghĩa rõ, chẳng hạn một tiêu chí đủ điều kiện đã được xác minh.
- \(S\): điểm rủi ro.
- \(\hat Y\): chuyển hồ sơ sang bước duyệt, yêu cầu bổ sung hoặc từ chối.

Phải định nghĩa \(Y\) cẩn thận. Nếu nhãn chỉ là quyết định lịch sử của tổ chức, nó có thể phản ánh chính sách cũ chứ không phải outcome độc lập mà ta thực sự muốn dự đoán.

## 3. Các nguồn thiên lệch

| Nguồn | Biểu hiện | Câu hỏi điều tra |
|---|---|---|
| Historical bias | Nhãn phản ánh bất bình đẳng hoặc chính sách cũ | Nhãn có đại diện outcome mong muốn không? |
| Representation bias | Một nhóm ít xuất hiện trong training | Dữ liệu có bao phủ quần thể triển khai không? |
| Sampling bias | Cách chọn mẫu phụ thuộc nhóm hoặc outcome | Ai có cơ hội đi vào tập dữ liệu? |
| Measurement bias | Feature đo lường có sai số khác nhau giữa nhóm | Cùng một giá trị có cùng ý nghĩa ở các nhóm không? |
| Label bias | Quy tắc gán nhãn không nhất quán | Annotator hoặc quy trình có tiêu chuẩn khác nhau không? |
| Aggregation bias | Dùng một mô hình/quan hệ chung cho các nhóm khác nhau | Có cấu trúc nhóm quan trọng bị bỏ qua không? |
| Evaluation bias | Test set không đại diện hoặc thiếu subgroup | Metric có phản ánh người dùng thật không? |
| Deployment bias | Cách con người dùng output khác giả định thiết kế | Mô hình được dùng cho quyết định nào trên thực tế? |

Một hệ thống có thể chịu nhiều nguồn thiên lệch đồng thời. Chọn biện pháp trước khi xác định nguồn thường dẫn đến xử lý triệu chứng thay vì vấn đề.

## 4. Bắt đầu bằng quyết định và tác động

Trước khi chọn fairness metric, hãy mô tả:

1. Hệ thống dự đoán điều gì?
2. Ai hoặc điều gì chịu tác động của quyết định?
3. Quyết định có thể đảo ngược hay không?
4. False positive và false negative gây hậu quả gì?
5. Có con người xem xét hoặc quyền khiếu nại không?
6. Nhóm nào cần được đánh giá riêng?
7. Thuộc tính nhóm nào được phép và cần thiết cho audit?

Ví dụ, trong phát hiện gian lận, tăng recall có thể làm tăng số giao dịch hợp lệ bị giữ lại. Trong tuyển dụng, một quyết định tự động có thể ảnh hưởng cơ hội việc làm và cần quy trình xem xét khác với một gợi ý xếp hạng nội bộ. Fairness metric cần phản ánh loại tác động cụ thể.

## 5. Fairness ở cấp nhóm và cấp cá nhân

### Group fairness

Group fairness so sánh một metric giữa các nhóm được xác định bởi thuộc tính \(A\). Ví dụ, so sánh selection rate hoặc false negative rate giữa các nhóm.

### Individual fairness

Individual fairness quan tâm đến việc những cá nhân tương tự nhau theo các tiêu chí có liên quan nên nhận quyết định tương tự.

Khó khăn là xác định “tương tự” theo cách hợp lệ và có ý nghĩa. Một khoảng cách trong feature space không tự động là khoảng cách công bằng: feature có thể chứa proxy hoặc phản ánh cơ hội không đồng đều.

Hai góc nhìn này bổ sung cho nhau. Đạt một metric group fairness không bảo đảm mọi cá nhân được đối xử hợp lý; ngược lại, một quy tắc có vẻ nhất quán với từng cặp cá nhân vẫn có thể tạo chênh lệch ở cấp nhóm.

## 6. Demographic parity

Demographic parity yêu cầu tỷ lệ được chọn/nhận quyết định dương tương tự giữa các nhóm:

\[
P(\hat Y=1\mid A=a)
\approx
P(\hat Y=1\mid A=b).
\]

Selection rate của nhóm \(a\):

\[
SR_a=P(\hat Y=1\mid A=a).
\]

Một dạng chênh lệch:

\[
DP\ difference=\max_a SR_a-\min_a SR_a.
\]

Demographic parity hữu ích khi mục tiêu là cân bằng cơ hội được chọn ở cấp nhóm. Tuy nhiên, nó không xem xét trực tiếp nhãn thật \(Y\), nên không cho biết các nhóm có cùng TPR hoặc FPR hay không.

## 7. Equal opportunity và equalized odds

### Equal opportunity

Equal opportunity yêu cầu true positive rate tương tự giữa các nhóm:

\[
TPR_a=P(\hat Y=1\mid Y=1,A=a).
\]

Mục tiêu là người thực sự thuộc lớp dương có cơ hội được nhận diện tương đương giữa các nhóm.

### Equalized odds

Equalized odds yêu cầu cả true positive rate và false positive rate tương tự:

\[
TPR_a\approx TPR_b,
\qquad
FPR_a\approx FPR_b.
\]

Equalized odds kiểm soát hai loại lỗi có điều kiện theo nhãn thật. Điều này có thể phù hợp khi cả false positive và false negative đều gây tác động đáng kể.

### Không có metric tốt nhất cho mọi bài toán

Demographic parity, equal opportunity và equalized odds thể hiện các mục tiêu khác nhau. Chọn metric chỉ vì thư viện có sẵn hoặc vì nó tạo ra kết quả đẹp là không đủ; cần giải thích tại sao metric phù hợp với quyết định và harm model.

## 8. Predictive parity và calibration

### Predictive parity

Predictive parity yêu cầu positive predictive value tương tự giữa các nhóm:

\[
PPV_a=P(Y=1\mid \hat Y=1,A=a).
\]

Điều này quan tâm đến độ chính xác của các trường hợp được chọn.

### Calibration theo nhóm

Một score được calibration trong từng nhóm nếu:

\[
P(Y=1\mid S=s,A=a)\approx s.
\]

Ví dụ, trong nhóm có score 0,8, khoảng 80% trường hợp tương ứng nên có outcome dương theo định nghĩa nhãn và quần thể đánh giá.

Calibration không đồng nghĩa với equalized odds hoặc demographic parity. Mỗi tiêu chí trả lời một câu hỏi khác nhau.

## 9. Các tiêu chí fairness có thể xung đột

Khi base rate \(P(Y=1\mid A=a)\) khác nhau giữa các nhóm và dự đoán không hoàn hảo, một số tiêu chí như calibration/predictive parity và equalized odds có thể không đồng thời đạt được theo các điều kiện phổ biến.

Điều này có nghĩa:

- Không thể chỉ chọn một dashboard metric rồi tuyên bố hệ thống công bằng.
- Cần xác định harm nào cần ưu tiên giảm.
- Cần công khai metric nào được tối ưu và metric nào còn chênh lệch.
- Cần giải thích đánh đổi cho người chịu tác động và chủ sở hữu quyết định.

Không nên diễn giải việc các metric xung đột thành lý do bỏ qua fairness. Nó cho thấy cần một quyết định chính sách minh bạch và kiểm tra hậu quả cụ thể.

## 10. Kiểm tra theo nhóm giao thoa

Một nhóm lớn có thể che giấu bất lợi của nhóm giao thoa (intersectional group).

Ví dụ:

- Nhóm giới tính A nhìn chung có recall tương đương nhóm B.
- Nhưng recall ở nhóm tuổi lớn thuộc A có thể thấp hơn đáng kể.
- Một nhóm giao thoa nhỏ có thể chịu false negative cao dù metric tổng thể tốt.

Nên kiểm tra các tổ hợp có ý nghĩa và đủ dữ liệu:

- Nhóm thuộc tính thứ nhất.
- Nhóm thuộc tính thứ hai.
- Giao của hai hoặc nhiều thuộc tính.

Không tạo hàng trăm subgroup tùy ý rồi chỉ báo nhóm xấu nhất mà không xét multiple comparisons, cỡ mẫu và khoảng bất định. Kết quả slice nhỏ cần được coi là tín hiệu điều tra.

## 11. Đo baseline trước khi can thiệp

Trước khi thay đổi dữ liệu hoặc thuật toán, tạo baseline gồm:

- Metric chất lượng tổng thể.
- Metric chất lượng theo từng nhóm.
- Selection rate theo nhóm.
- TPR và FPR theo nhóm.
- PPV hoặc precision theo nhóm.
- Calibration theo nhóm nếu score được dùng như xác suất.
- Sample count và class support.
- Confidence interval hoặc phương pháp ước lượng độ bất định.

Ghi rõ:

- Định nghĩa nhóm và cách xử lý missing sensitive attribute.
- Positive label là gì.
- Threshold đang dùng.
- Phiên bản dữ liệu và model.
- Thời điểm và quần thể đánh giá.

Không so sánh hai báo cáo nếu định nghĩa nhãn, tập dữ liệu hoặc threshold khác nhau mà không điều chỉnh cách diễn giải.

## 12. Can thiệp ở cấp dữ liệu (pre-processing)

Pre-processing intervention thay đổi dữ liệu hoặc trọng số trước khi fit mô hình.

Các hướng thường gặp:

- Bổ sung dữ liệu từ nhóm thiếu đại diện.
- Kiểm tra và sửa quy trình gán nhãn.
- Cải thiện đo lường feature giữa các nhóm.
- Lấy mẫu phân tầng có kiểm soát.
- Reweighting để giảm chênh lệch ảnh hưởng của các nhóm.
- Tạo feature có ý nghĩa nghiệp vụ thay cho proxy gây sai lệch.

Mục tiêu không phải làm dữ liệu có tỷ lệ nhóm bằng nhau bằng mọi giá. Cần hiểu cơ chế tạo dữ liệu và phân phối deployment.

## 13. Bổ sung dữ liệu và kiểm tra chất lượng nhãn

Nếu một nhóm ít xuất hiện hoặc có nhãn kém tin cậy:

1. Xác định nhóm và loại outcome thiếu.
2. Kiểm tra quy trình lấy mẫu.
3. Thu thập thêm mẫu đại diện theo protocol rõ ràng.
4. Dùng rubric gán nhãn thống nhất.
5. Rà soát bất đồng giữa annotator.
6. Đánh giá lại hiệu suất trên một tập giữ riêng.

Không nên chỉ nhân bản mẫu hiện có rồi xem đó là dữ liệu mới. Oversampling có thể thay đổi trọng số trong training nhưng không bổ sung đa dạng thông tin thực.

Nếu nhãn lịch sử chứa quyết định chủ quan, cần xác định nhãn có phải outcome phù hợp hay chỉ là proxy cho quyết định cũ.

## 14. Reweighting theo nhóm và nhãn

Một cách tiền xử lý là gán trọng số để mỗi tổ hợp nhóm và nhãn có ảnh hưởng được điều chỉnh trong training.

Một công thức reweighing cơ bản:

\[
w(a,y)=\frac{P(A=a)P(Y=y)}{P(A=a,Y=y)}.
\]

Trọng số này làm cho phân phối có trọng số của \(A\) và \(Y\) gần độc lập hơn theo thiết kế reweighing.

### Ý nghĩa

- Tổ hợp nhóm/nhãn ít xuất hiện có thể nhận trọng số cao hơn.
- Tổ hợp xuất hiện nhiều hơn tương đối có thể nhận trọng số thấp hơn.
- Estimator học từ loss có trọng số thay vì đếm mỗi hàng như nhau.

### Hạn chế

- Trọng số lớn có thể làm variance tăng.
- Nếu một tổ hợp không có mẫu, không thể tạo thông tin từ trọng số.
- Làm độc lập \(A\) và \(Y\) trong weighted data không chứng minh quan hệ nhân quả hoặc công bằng ở mọi khía cạnh.
- Reweighting có thể làm thay đổi utility và calibration.

Trọng số phải được tính từ training fold hiện tại. Không tính từ toàn bộ dữ liệu trước cross-validation.

## 15. Sampling theo nhóm

Có thể lấy mẫu để tăng độ hiện diện của nhóm thiếu đại diện trong training:

- Stratified sampling theo group và label.
- Oversampling có kiểm soát trong training fold.
- Undersampling khi nhóm lớn áp đảo quá mức và có thể bỏ bớt mẫu mà vẫn giữ thông tin.

Validation và test nên giữ phân phối mục tiêu hoặc có trọng số đánh giá được định nghĩa rõ. Nếu cố tình lấy mẫu test theo thiết kế case-control hoặc stratified, cần dùng trọng số thích hợp để ước lượng metric cho quần thể deployment.

Không được nhân bản hoặc tạo dữ liệu tổng hợp trước khi chia folds, vì mẫu tương tự có thể lọt sang validation/test.

## 16. Xử lý proxy feature

Bỏ thuộc tính nhạy cảm \(A\) khỏi \(X\) không đảm bảo loại bỏ ảnh hưởng của \(A\).

Các feature khác có thể là proxy:

- Mã vùng có thể tương quan với điều kiện kinh tế.
- Lịch sử sử dụng dịch vụ có thể phản ánh khả năng tiếp cận.
- Tên trường hoặc khoảng thời gian có thể mang thông tin nhóm.

### Quy trình kiểm tra

1. Liệt kê feature có thể là proxy theo hiểu biết miền.
2. Kiểm tra phân phối feature theo nhóm.
3. Đánh giá khả năng dự đoán \(A\) từ các feature còn lại như một tín hiệu điều tra.
4. Kiểm tra tác động khi loại hoặc biến đổi feature.
5. Đánh giá utility và fairness theo cùng protocol.

Khả năng dự đoán \(A\) từ \(X\) không tự chứng minh feature đó không hợp lệ. Feature có thể phản ánh yếu tố liên quan chính đáng. Quyết định giữ/bỏ cần dựa trên mục tiêu, quan hệ nhân quả, tính hợp lệ nghiệp vụ và bối cảnh pháp lý.

## 17. Can thiệp trong huấn luyện (in-processing)

In-processing thay đổi cách mô hình học:

- Dùng sample weights hoặc class/group weights.
- Thêm regularization liên quan đến chênh lệch metric.
- Tối ưu objective đa mục tiêu giữa utility và fairness.
- Dùng ràng buộc fairness trong quá trình học.
- Adversarial debiasing để giảm thông tin nhóm trong representation theo một mục tiêu xác định.

### Fairness-aware objective

Một dạng khái quát:

\[
\mathcal L(\theta)
=
\mathcal L_{prediction}(\theta)
+\lambda\mathcal L_{fairness}(\theta).
\]

Trong đó:

- \(\mathcal L_{prediction}\) đo sai số dự đoán.
- \(\mathcal L_{fairness}\) phạt một dạng chênh lệch đã chọn.
- \(\lambda\) điều khiển mức ưu tiên fairness so với prediction utility.

Tăng \(\lambda\) có thể giảm disparity theo metric được tối ưu nhưng cũng có thể làm giảm chất lượng dự đoán hoặc làm tăng disparity ở metric khác.

### Adversarial debiasing

Một mô hình phụ cố gắng dự đoán thuộc tính nhóm từ representation. Bộ mã hóa được huấn luyện để giữ thông tin dự đoán \(Y\) nhưng làm giảm khả năng khôi phục \(A\) theo mục tiêu adversarial.

Phương pháp này không bảo đảm xóa mọi proxy hoặc đạt fairness metric mong muốn. Cần đánh giá trực tiếp trên nhóm và điều kiện triển khai.

## 18. Class weighting và group weighting

Class weighting điều chỉnh đóng góp của nhãn; group weighting điều chỉnh đóng góp của nhóm; có thể kết hợp theo thiết kế nhưng cần tránh trọng số quá lớn.

Ví dụ:

- Tăng trọng số false negative của một lớp quan trọng.
- Tăng ảnh hưởng của các nhóm ít đại diện trong training.
- Dùng trọng số dựa trên xác suất lấy mẫu.

Các trọng số cần được xác định từ training data và mục tiêu đã định trước. Nếu điều chỉnh trọng số bằng validation nhiều lần, validation có thể bị overfit như khi tìm hyperparameter.

Không nhầm class balance với fairness. Cân bằng số lượng lớp không nhất thiết cân bằng cơ hội giữa các nhóm; hai trục này có thể giao nhau.

## 19. Can thiệp ở cấp quyết định (post-processing)

Post-processing thay đổi cách chuyển score thành quyết định sau khi mô hình đã fit.

Các phương án:

- Chọn threshold dựa trên chi phí sai số.
- Tối ưu threshold theo một fairness constraint đã xác định.
- Dùng reject option hoặc abstention ở vùng score không chắc chắn.
- Chuyển trường hợp nhạy cảm hoặc khó cho human review.
- Dùng quy trình appeal hoặc kiểm tra bổ sung.

### Threshold chung

Một threshold chung áp dụng cho tất cả nhóm dễ triển khai và dễ giải thích, nhưng có thể tạo TPR/FPR khác nhau nếu score distribution hoặc base rate khác nhau.

### Threshold theo nhóm

Một số post-processing method chọn threshold khác nhau theo nhóm để cải thiện một tiêu chí group fairness cụ thể. Điều này có thể tạo trade-off về calibration, utility, tính ổn định và cách sử dụng sensitive attribute.

Threshold theo nhóm cũng có thể bị giới hạn bởi pháp luật, chính sách tổ chức hoặc yêu cầu sản phẩm. Không được mặc định rằng cách này luôn được phép hoặc luôn công bằng; cần đánh giá bối cảnh áp dụng và cơ chế giám sát.

## 20. Abstention và human review

Hệ thống có thể từ chối đưa ra quyết định tự động khi:

- Score nằm trong vùng bất định.
- Đầu vào thiếu dữ liệu quan trọng.
- Mẫu nằm ngoài phạm vi đã kiểm chứng.
- Một nhóm có rủi ro lỗi cao hơn và quyết định có tác động lớn.

Abstention không tự động tạo fairness. Nếu nhóm này bị chuyển sang review thường xuyên hơn, cần đo:

- Tỷ lệ referral theo nhóm.
- Thời gian chờ.
- Kết quả sau human review.
- Tỷ lệ appeal thành công.
- Chi phí và khả năng tiếp cận quy trình review.

Human review cũng có thể mang thiên lệch. Cần hướng dẫn, đào tạo, audit và cơ chế ghi nhận quyết định của người xem xét.

## 21. Chọn can thiệp theo nguồn thiên lệch

| Nguồn nghi ngờ | Can thiệp ưu tiên để thử | Chỉ số cần theo dõi |
|---|---|---|
| Thiếu đại diện | Thu thập dữ liệu, sampling hoặc reweighting | Utility và group metrics |
| Nhãn không nhất quán | Audit và gán nhãn lại | Agreement, error rate, subgroup metrics |
| Measurement bias | Chuẩn hóa cách đo, kiểm tra thiết bị | Missing/error rates và metric theo nhóm |
| Proxy feature | Kiểm tra/điều chỉnh feature theo cơ sở hợp lệ | Utility, disparity, stability |
| Objective không phù hợp | Fairness-aware loss hoặc constraints | Fairness/utility trade-off |
| Threshold gây chênh lệch | Threshold/decision policy evaluation | TPR, FPR, PPV, selection rate |
| Quy trình review bất bình đẳng | Human review policy và appeal | Referral rate, delay, outcome |
| Feedback loop | Giám sát và thiết kế thu thập outcome độc lập | Drift, label quality, group harm |

Đây là gợi ý điều tra, không phải mapping tự động. Có thể cần kết hợp nhiều biện pháp, nhưng nên thay đổi từng thành phần có thể tách biệt để hiểu tác động.

## 22. Đánh giá can thiệp có kiểm soát

Để so sánh baseline và phiên bản đã can thiệp:

1. Xác định metric chính về utility và fairness.
2. Xác định nhóm, positive label và quyết định được kiểm tra.
3. Tách train, validation và test theo đúng cấu trúc dữ liệu.
4. Fit preprocessing, reweighting hoặc sampler chỉ trên training fold.
5. Chọn hyperparameter và threshold bằng validation/inner CV.
6. Khóa pipeline và policy.
7. Đánh giá baseline và intervention trên cùng test units.
8. Báo metric tổng thể, theo nhóm và giao thoa.
9. Báo confidence interval, sample counts và guardrails.
10. Xác nhận trên dữ liệu hoặc giai đoạn độc lập khi có thể.

Nếu thay đồng thời dataset, loss, threshold và quy trình review, sẽ khó biết yếu tố nào làm thay đổi kết quả.

## 23. Không để sensitive attribute rò rỉ vào quy trình đánh giá

Sensitive attribute có thể cần thiết để audit fairness, nhưng phải được quản lý phù hợp:

- Xác định mục đích thu thập và quyền truy cập.
- Lưu riêng hoặc giới hạn quyền truy cập khi cần.
- Không đưa vào feature model nếu không có cơ sở và phê duyệt phù hợp.
- Không loại bỏ cột khỏi audit chỉ vì không dùng trong prediction.
- Ghi rõ cách xử lý missing/unknown group.

Nếu không có dữ liệu thuộc tính nhóm, không thể tính một số group fairness metrics trực tiếp. Không nên suy đoán sensitive attribute từ tên, địa chỉ hoặc proxy để gán nhóm cho cá nhân nếu không có cơ sở và phê duyệt thích hợp.

## 24. Đánh giá theo subgroup và độ bất định

Với mỗi nhóm, báo:

- Số lượng mẫu.
- Số positive và negative.
- Selection rate.
- TPR, FPR, precision hoặc PPV.
- Calibration nếu cần.
- Confidence interval hoặc phương pháp ước lượng phù hợp.

Một disparity lớn ở nhóm rất nhỏ có thể là tín hiệu quan trọng nhưng độ bất định cũng lớn. Không bỏ qua nhóm nhỏ; thay vào đó, báo rõ giới hạn dữ liệu và lên kế hoạch thu thập/đánh giá thêm.

Khi có nhiều subgroup hoặc nhiều fairness metrics, số phép so sánh tăng. Cần xác định trước nhóm/metric chính, phân biệt phân tích xác nhận và khám phá, và thận trọng với các kết quả cực đoan được tìm thấy sau nhiều lần thử.

## 25. Trade-off giữa fairness, utility và calibration

Một can thiệp có thể:

- Giảm chênh lệch TPR nhưng tăng FPR.
- Tăng selection rate của nhóm này nhưng làm tăng false positive.
- Giảm disparity tổng thể nhưng giảm accuracy.
- Cải thiện group metric nhưng làm calibration kém.
- Tăng coverage tự động nhưng tăng số quyết định sai ở một nhóm.

Nên trình bày một bảng trade-off:

| Phiên bản | Utility chính | Fairness metric | Calibration | Chi phí/latency |
|---|---:|---:|---:|---:|
| Baseline | Đo | Đo | Đo | Đo |
| Data intervention | Đo | Đo | Đo | Đo |
| Training intervention | Đo | Đo | Đo | Đo |
| Decision intervention | Đo | Đo | Đo | Đo |

Không có một phiên bản tối ưu trên mọi trục. Quyết định cuối cần dựa trên mức harm chấp nhận được, yêu cầu nghiệp vụ, người chịu tác động và các ràng buộc áp dụng.

## 26. Feedback loop sau triển khai

Quyết định mô hình có thể ảnh hưởng đến dữ liệu được quan sát sau này.

Ví dụ:

- Hồ sơ bị từ chối không tạo ra lịch sử trả nợ quan sát được.
- Giao dịch bị chặn không có outcome giống giao dịch được cho qua.
- Người dùng được gợi ý nội dung nào đó có xu hướng tương tác với nội dung được gợi ý.

Khi đó, nhãn quan sát được phụ thuộc quyết định trước. Nếu huấn luyện lại trực tiếp trên dữ liệu này mà không xem xét selection mechanism, thiên lệch có thể tự củng cố.

Biện pháp có thể gồm:

- Thu thập outcome độc lập hoặc qua quy trình audit phù hợp.
- Ghi lại policy đã tạo ra quan sát.
- Kiểm tra tỷ lệ quan sát được theo nhóm.
- Thiết kế exploration hoặc randomized audit trong giới hạn được phê duyệt.
- Không xem nhãn thiếu do quyết định cũ là nhãn âm.

## 27. Giám sát fairness trong production

Fairness không kết thúc ở lần đánh giá offline. Sau triển khai, cần theo dõi:

- Metric theo nhóm khi nhãn đã có.
- Selection/referral rate theo nhóm.
- Tỷ lệ missing và chất lượng feature theo nhóm.
- Phân phối score và threshold crossings.
- Calibration theo nhóm.
- Tỷ lệ appeal, override và kết quả human review.
- Drift và thay đổi population.

### Khi nhãn đến trễ

Nếu outcome chỉ xuất hiện sau nhiều tuần hoặc tháng:

- Theo dõi trước các chỉ báo feature và decision rate.
- Không gọi feature parity là bằng chứng fairness outcome.
- Cập nhật group metrics khi nhãn đã đủ trưởng thành.
- Ghi rõ cửa sổ thời gian và tỷ lệ nhãn còn thiếu.

### Quy trình phản ứng

1. Phát hiện disparity hoặc thay đổi vượt ngưỡng.
2. Kiểm tra sample count, label maturity và data quality.
3. Xác định nhóm và loại harm.
4. Tạm giới hạn tự động hóa nếu rủi ro nghiêm trọng.
5. Điều tra nguyên nhân và thử can thiệp trên development data.
6. Xác nhận trên tập độc lập.
7. Ghi lại quyết định và theo dõi sau thay đổi.

## 28. Ví dụ Python: đo fairness theo nhóm bằng Fairlearn

Ví dụ sử dụng MetricFrame để tính metric tổng thể và theo từng nhóm. sensitive_features chỉ dùng cho audit trong đoạn mã này.

~~~python
from fairlearn.metrics import (
    MetricFrame,
    selection_rate,
    true_positive_rate,
    false_positive_rate,
    demographic_parity_difference,
    equalized_odds_difference,
)
from sklearn.metrics import accuracy_score, precision_score

# y_test, y_pred và A_test phải cùng thứ tự và cùng số dòng.
metrics = {
    "accuracy": accuracy_score,
    "precision": lambda y_true, y_hat: precision_score(
        y_true, y_hat, zero_division=0
    ),
    "selection_rate": selection_rate,
    "tpr": true_positive_rate,
    "fpr": false_positive_rate,
}

frame = MetricFrame(
    metrics=metrics,
    y_true=y_test,
    y_pred=y_pred,
    sensitive_features=A_test,
)

print("Overall metrics:")
print(frame.overall)
print("By group:")
print(frame.by_group)

print(
    "Demographic parity difference:",
    demographic_parity_difference(
        y_test,
        y_pred,
        sensitive_features=A_test,
    ),
)
print(
    "Equalized odds difference:",
    equalized_odds_difference(
        y_test,
        y_pred,
        sensitive_features=A_test,
    ),
)
~~~

MetricFrame giúp nhìn metric theo nhóm, nhưng không tự kết luận mô hình công bằng. Cần xác định positive label, nhóm, cỡ mẫu và tiêu chí fairness phù hợp. Nếu dữ liệu có nhóm giao thoa, có thể tạo một biến group kết hợp theo định nghĩa được phê duyệt và kiểm tra support trước khi diễn giải.

## 29. Ví dụ Python: reweighting trên training data

Ví dụ minh họa công thức reweighing theo group và label. Chỉ tính trọng số từ training fold; estimator phải hỗ trợ sample_weight.

~~~python
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

def compute_reweighing_weights(group, y):
    audit = pd.DataFrame({
        "group": np.asarray(group),
        "label": np.asarray(y),
    })
    if audit.isna().any().any():
        raise ValueError(
            "Resolve missing group/label values before computing weights."
        )

    p_group = audit["group"].value_counts(normalize=True)
    p_label = audit["label"].value_counts(normalize=True)
    p_joint = audit.groupby(["group", "label"]).size() / len(audit)

    weights = []
    for group_value, label_value in zip(
        audit["group"],
        audit["label"],
    ):
        key = (group_value, label_value)
        if key not in p_joint.index:
            raise ValueError("A group-label cell has no training examples.")

        weight = (
            p_group.loc[group_value]
            * p_label.loc[label_value]
            / p_joint.loc[key]
        )
        weights.append(weight)

    return np.asarray(weights, dtype=float)


# Compute weights from the current training fold only.
train_weights = compute_reweighing_weights(A_train, y_train)

model = LogisticRegression(max_iter=2000)
model.fit(
    X_train,
    y_train,
    sample_weight=train_weights,
)
~~~

Đây là minh họa cho estimator hỗ trợ sample_weight. Nếu dùng cross-validation, phải tính lại weights trong từng lần fit, không tính một lần trên toàn bộ dataset. Cần kiểm tra phân phối trọng số và ảnh hưởng đến utility, calibration cùng fairness metrics.

## 30. Ví dụ Python: post-processing threshold theo ràng buộc

Ví dụ dưới dùng ThresholdOptimizer của Fairlearn để minh họa post-processing theo equalized odds. Base estimator đã được fit trên training data; threshold policy được fit bằng validation data và sensitive features tương ứng.

~~~python
from fairlearn.postprocessing import ThresholdOptimizer
from sklearn.linear_model import LogisticRegression

base_model = LogisticRegression(max_iter=2000)
base_model.fit(X_train, y_train)

postprocessor = ThresholdOptimizer(
    estimator=base_model,
    constraints="equalized_odds",
    objective="balanced_accuracy_score",
    prefit=True,
    predict_method="predict_proba",
)

# Fit decision policy on validation data, not on the final test set.
postprocessor.fit(
    X_valid,
    y_valid,
    sensitive_features=A_valid,
)

test_prediction = postprocessor.predict(
    X_test,
    sensitive_features=A_test,
)
~~~

Post-processing có thể dùng ngẫu nhiên hóa để đạt ràng buộc theo kỳ vọng. Cần đánh giá tính ổn định, khả năng tái lập và trải nghiệm người dùng. Việc sử dụng sensitive feature tại thời điểm quyết định phải được xem xét theo bối cảnh pháp lý và chính sách áp dụng; ví dụ này không phải khuyến nghị triển khai cho mọi lĩnh vực.

## 31. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Chỉ bỏ sensitive feature khỏi X | Proxy vẫn có thể mang thông tin nhóm | Audit proxy và metric theo nhóm |
| Dùng demographic parity cho mọi bài toán | Không phản ánh mọi loại harm | Chọn metric theo quyết định và rủi ro |
| Chỉ báo fairness metric tổng | Che giấu nhóm giao thoa | Báo subgroup, support và uncertainty |
| Coi metric bằng nhau là công bằng tuyệt đối | Bỏ qua chất lượng nhãn và tác động cá nhân | Kết hợp audit định tính và định lượng |
| Reweight trên toàn bộ dữ liệu trước CV | Leakage từ validation/test | Tính weights trong từng training fold |
| Chỉ cân bằng số lượng nhóm | Không xử lý measurement/label bias | Kiểm tra nguồn dữ liệu và nhãn |
| Dùng threshold theo nhóm mà không đánh giá bối cảnh | Có thể vi phạm chính sách hoặc tạo harm khác | Rà soát pháp lý, chính sách và tác động |
| Fit threshold trên test | Test bị dùng trong model selection | Chọn policy trên validation |
| Dùng nhãn lịch sử như ground truth tuyệt đối | Có thể tái tạo quyết định cũ | Xác minh outcome và quy trình labeling |
| Chỉ tối ưu một fairness metric | Có thể làm metric khác xấu đi | Báo trade-off utility/fairness/calibration |
| Không xét cỡ mẫu nhóm nhỏ | Disparity có thể rất bất định | Báo support và CI, thu thập thêm dữ liệu |
| Không theo dõi sau triển khai | Population và policy có thể thay đổi | Monitoring theo nhóm và label maturity |
| Bỏ qua feedback loop | Dữ liệu tương lai phụ thuộc quyết định hiện tại | Audit selection mechanism và outcome |
| Coi human review luôn trung lập | Reviewer cũng có thể thiên lệch | Chuẩn hóa rubric và audit quyết định |

## 32. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Chọn fairness metric

Một hệ thống sàng lọc hồ sơ muốn giảm việc bỏ sót những ứng viên thực sự đáp ứng tiêu chí công việc.

1. Metric nào có thể phù hợp để theo dõi cơ hội được nhận diện?
2. Metric nào khác cần xem để kiểm soát false positive?
3. Vì sao không nên chỉ dùng selection rate?

### Bài 2 — Reweighting

Một tổ hợp group-label xuất hiện rất ít trong training. Reweighing tạo trọng số rất lớn cho các mẫu thuộc tổ hợp đó.

1. Lợi ích kỳ vọng là gì?
2. Rủi ro của trọng số lớn?
3. Cần kiểm tra gì trước khi dùng?

### Bài 3 — Proxy feature

Mô hình không dùng thuộc tính nhóm A nhưng vẫn có disparity lớn. Một feature địa lý dự đoán A rất tốt.

Có thể kết luận feature địa lý phải bị loại không? Hãy nêu quy trình điều tra.

### Bài 4 — Fairness metric conflict

Base rate của hai nhóm khác nhau và mô hình không hoàn hảo. Nhóm dự án muốn đồng thời đạt calibration theo nhóm và equalized odds.

Vì sao mục tiêu có thể xung đột? Cần làm rõ điều gì trước khi chọn policy?

### Bài 5 — Threshold policy

Một postprocessor giảm chênh lệch TPR nhưng làm tăng referral rate ở một nhóm.

Những chỉ số và tác động nào cần xem trước khi triển khai?

### Bài 6 — Intersectional audit

Metric tổng thể và metric của hai nhóm lớn gần bằng nhau, nhưng một nhóm giao thoa có recall thấp.

Vì sao kết quả tổng che giấu vấn đề? Cần báo cáo và xác minh thế nào?

### Bài 7 — Feedback loop

Một mô hình tín dụng từ chối một số hồ sơ. Vì không được cấp khoản vay, outcome trả nợ của các hồ sơ đó không thể quan sát.

Vì sao nhãn thiếu không thể được xem là nhãn âm? Đề xuất một cách thu thập bằng chứng bổ sung có kiểm soát.

### Gợi ý tự đối chiếu

1. Equal opportunity/TPR parity có thể phù hợp nếu trọng tâm là giảm bỏ sót người đủ điều kiện. Cần xem FPR hoặc precision để hiểu số người không đủ điều kiện bị chọn nhầm. Selection rate không dùng nhãn thật nên không mô tả trực tiếp false negative.
2. Trọng số có thể tăng ảnh hưởng của tổ hợp hiếm. Trọng số lớn làm variance và độ nhạy tăng; kiểm tra số mẫu, chất lượng nhãn, phân phối weights, clipping sensitivity và utility/fairness trên validation.
3. Chưa thể kết luận. Kiểm tra feature có liên quan hợp lệ đến quyết định không, nó là proxy của yếu tố nào, tác động khi ablate, khả năng thay bằng feature ít gây hại hơn và bối cảnh pháp lý/nghiệp vụ.
4. Khi base rate khác nhau và dự đoán không hoàn hảo, một số tiêu chí predictive parity/calibration và equalized odds không thể đồng thời thỏa theo các điều kiện phổ biến. Cần xác định harm ưu tiên, mục tiêu policy và người chịu tác động.
5. Xem TPR, FPR, PPV, selection/referral rate, calibration, số người cần review, thời gian chờ và chi phí. Đánh giá trên validation/test tách biệt và rà soát việc sử dụng sensitive attribute.
6. Metric của nhóm lớn là trung bình có trọng số theo số mẫu, có thể che nhóm giao thoa nhỏ. Báo sample count, class support, CI và xác minh chất lượng nhãn; thu thập thêm dữ liệu nếu cần.
7. Không có outcome trả nợ quan sát không có nghĩa người bị từ chối sẽ không trả nợ. Có thể thiết kế audit độc lập hoặc quy trình thu thập outcome được phê duyệt, có kiểm soát rủi ro và ghi nhận cơ chế selection.

## 33. Checklist giảm thiên lệch

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Decision | Quyết định và tác động lên người dùng đã được mô tả rõ chưa? |
| Labels | Nhãn có phản ánh outcome cần dự đoán hay quyết định lịch sử? |
| Groups | Nhóm audit và sensitive attributes có định nghĩa hợp lệ không? |
| Baseline | Có utility và fairness metrics theo nhóm trước can thiệp không? |
| Intersection | Có kiểm tra các nhóm giao thoa quan trọng không? |
| Data | Dữ liệu có đại diện và chất lượng nhãn/đo lường tương đương không? |
| Reweighting | Weights có được tính trong training fold và kiểm tra độ lớn không? |
| Training | Objective/constraints có phù hợp với fairness goal đã chọn không? |
| Decision | Threshold hoặc abstention policy có được chọn trên validation không? |
| Trade-off | Có báo utility, fairness, calibration và operational cost không? |
| Uncertainty | Có sample counts và khoảng bất định cho subgroup không? |
| Test | Final test có được giữ ngoài quá trình chọn can thiệp không? |
| Governance | Việc dùng sensitive attributes có được quản lý và phê duyệt không? |
| Feedback | Nhãn thiếu và outcome bị selection có được xử lý đúng không? |
| Monitoring | Có theo dõi fairness theo nhóm sau triển khai không? |
| Recourse | Người chịu tác động có cách yêu cầu xem xét hoặc sửa dữ liệu không? |

**Ghi nhớ:** Giảm thiên lệch bắt đầu từ việc hiểu quyết định và nguồn gây hại, sau đó chọn can thiệp đúng tầng. Can thiệp dữ liệu có thể cải thiện coverage, nhãn và trọng số; can thiệp huấn luyện thay đổi objective hoặc ràng buộc; can thiệp quyết định thay đổi threshold, abstention hoặc quy trình review. Không có một fairness metric hay kỹ thuật phù hợp cho mọi bài toán. Hãy đo baseline, kiểm tra nhóm giao thoa, báo trade-off và độ bất định, giữ test độc lập, rồi tiếp tục giám sát sau triển khai.
