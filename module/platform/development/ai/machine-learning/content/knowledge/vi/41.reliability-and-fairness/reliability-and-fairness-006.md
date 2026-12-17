# Selective prediction và chuyển trường hợp không chắc chắn cho con người

Trong nhiều hệ thống học máy, mô hình không nên buộc phải đưa ra dự đoán tự động cho mọi đầu vào. Một mẫu có thể thiếu thông tin, nằm ngoài phân phối huấn luyện, chứa tín hiệu mâu thuẫn hoặc có mức độ mơ hồ cao. Nếu mô hình vẫn đưa ra một nhãn với độ tự tin lớn, sai lầm có thể gây hậu quả đáng kể. **Selective prediction** cho phép mô hình dự đoán tự động trên những trường hợp đủ tin cậy và từ chối tự động (abstain) trên các trường hợp còn lại. Trong quy trình có con người tham gia, các trường hợp abstain được chuyển đến người có chuyên môn để xem xét.

Cách làm này tạo ra một đánh đổi giữa **coverage** (tỷ lệ mẫu được mô hình tự xử lý) và **selective risk** (mức lỗi trên phần mẫu được tự xử lý). Tăng mức thận trọng thường làm giảm coverage nhưng có thể giảm lỗi trong nhóm tự động. Tuy nhiên, từ chối dự đoán không làm biến mất rủi ro: nó chuyển công việc sang hàng đợi con người, nơi có giới hạn năng lực, độ trễ, sai sót và khác biệt giữa người đánh giá. Vì vậy, cần đánh giá cả mô hình lẫn quy trình chuyển tiếp cuối cùng.

Bài thuộc chương **Độ tin cậy và công bằng**, tập trung vào selective prediction và chuyển trường hợp không chắc chắn cho con người. Người học sẽ hiểu reject option, xây dựng risk-coverage curve, lựa chọn tín hiệu bất định và ngưỡng abstain, sử dụng prediction sets, thiết kế hàng đợi human review, đánh giá hiệu quả đầu-cuối và kiểm tra chênh lệch giữa các nhóm.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích selective prediction, abstention và human referral.
2. Phân biệt coverage, referral rate, selective risk và end-to-end risk.
3. Đọc risk-coverage curve và chọn điểm vận hành theo mục tiêu.
4. Sử dụng confidence, margin, entropy, ensemble disagreement và tín hiệu OOD một cách thận trọng.
5. Giải thích vì sao confidence cao không đồng nghĩa xác suất đúng đã được hiệu chỉnh.
6. Chọn threshold abstain trên validation và giữ test độc lập.
7. Mô tả cách dùng conformal prediction sets để phát hiện trường hợp mơ hồ.
8. Thiết kế hàng đợi chuyển tiếp theo mức độ rủi ro, độ khẩn cấp và năng lực chuyên viên.
9. Đánh giá chất lượng người duyệt, thời gian xử lý và kết quả cuối.
10. Kiểm tra coverage, risk, referral delay và human error theo phân khúc.
11. Phát hiện selective-label bias khi chỉ có nhãn của các mẫu được chuyển duyệt.
12. Xây dựng quy trình fallback và giám sát sau triển khai.

## 2. Selective prediction là gì?

Một bộ phân loại thông thường nhận đầu vào \(x\) và luôn trả về nhãn dự đoán:

\[
f:\mathcal{X}\rightarrow\mathcal{Y}.
\]

Selective prediction bổ sung một hàm lựa chọn:

\[
g:\mathcal{X}\rightarrow\{0,1\}.
\]

Trong đó:

- \(g(x)=1\): mô hình chấp nhận dự đoán tự động;
- \(g(x)=0\): mô hình abstain, không tự đưa ra quyết định cuối.

Hệ thống selective có thể biểu diễn:

\[
h(x)=
\begin{cases}
f(x), & g(x)=1,\\
\bot, & g(x)=0.
\end{cases}
\]

Ký hiệu \(\bot\) biểu thị trạng thái từ chối dự đoán hoặc cần xử lý bổ sung.

### 2.1. Abstention không phải là dự đoán một lớp mới

Abstain không có nghĩa mẫu thuộc về một class đặc biệt trong bài toán gốc. Nó là quyết định về việc mô hình có đủ điều kiện tự xử lý mẫu hay không.

Ví dụ, hệ thống phân loại ảnh y tế có thể trả về “viêm phổi” nếu đủ tin cậy, nhưng chuyển ảnh mờ hoặc có dấu hiệu bất thường ngoài phạm vi cho bác sĩ. “Cần bác sĩ xem xét” là trạng thái quy trình, không phải một chẩn đoán bệnh.

### 2.2. Human referral

Trong quy trình có người duyệt, \(\bot\) được chuyển thành một tác vụ:

1. Mô hình đánh giá đầu vào;
2. Mẫu đủ điều kiện được xử lý tự động;
3. Mẫu không đủ điều kiện được đưa vào hàng đợi;
4. Người có chuyên môn xem dữ liệu gốc và bằng chứng liên quan;
5. Người duyệt quyết định, yêu cầu thêm thông tin hoặc chuyển cấp;
6. Kết quả và lý do được ghi nhận để kiểm toán.

Referral là một hành động vận hành có chi phí và thời gian, không chỉ là một nhãn trong output.

### 2.3. Ví dụ

Một hệ thống hỗ trợ phân loại hồ sơ có thể áp dụng ba nhánh:

- Hồ sơ rõ ràng, rủi ro thấp: tự động phân loại;
- Hồ sơ có score không chắc chắn hoặc dữ liệu thiếu: chuyển nhân viên;
- Hồ sơ có dấu hiệu nghiêm trọng hoặc ngoài phạm vi: chuyển chuyên gia cấp cao.

Cách chia nhánh cần dựa trên chính sách nghiệp vụ và đánh giá rủi ro. Không nên dùng một ngưỡng confidence duy nhất cho mọi loại quyết định nếu hậu quả sai lầm khác nhau đáng kể.

## 3. Coverage, selective risk và referral rate

Ba đại lượng này mô tả phần việc mô hình nhận xử lý và chất lượng trên phần đó.

Gọi \(g(x)\) là hàm lựa chọn và \(L(f(x),y)\) là loss của dự đoán tự động.

### 3.1. Coverage

Coverage là tỷ lệ mẫu mà mô hình chấp nhận dự đoán:

\[
Coverage=P(g(X)=1).
\]

Trên tập đánh giá có \(N\) mẫu:

\[
\widehat{Coverage}
=
\frac{\sum_{i=1}^{N}g(x_i)}{N}.
\]

Nếu mô hình tự xử lý 800 trong 1.000 mẫu, coverage là 80%.

### 3.2. Referral rate

Nếu mọi mẫu bị từ chối đều được chuyển cho con người:

\[
ReferralRate=1-Coverage.
\]

Coverage 80% tương ứng referral rate 20%. Nếu có một nhánh bị loại bỏ, chờ thêm dữ liệu hoặc không thể xử lý, cần báo riêng thay vì gộp tất cả vào referral thành công.

### 3.3. Selective risk

Selective risk là lỗi kỳ vọng có điều kiện trên phần mẫu được chấp nhận:

\[
R_{sel}
=
E[L(f(X),Y)\mid g(X)=1].
\]

Với loss 0–1, đây là tỷ lệ dự đoán sai trong nhóm mô hình tự xử lý. Trên dữ liệu:

\[
\widehat R_{sel}
=
\frac{\sum_i g(x_i)\mathbf{1}[f(x_i)\ne y_i]}
{\sum_i g(x_i)}.
\]

Nếu mô hình tự xử lý 800 mẫu và sai 24 mẫu, selective risk là 3%.

### 3.4. Coverage và risk phải được đọc cùng nhau

Một hệ thống có thể giảm selective risk bằng cách từ chối gần như mọi mẫu. Khi coverage tiến gần 0, risk trên phần được chấp nhận có thể thấp nhưng hệ thống không còn hữu ích nếu không đủ người xử lý phần bị từ chối.

Ngược lại, coverage gần 100% có thể tạo nhiều quyết định tự động nhưng selective risk tăng. Mục tiêu là chọn điểm vận hành phù hợp giữa chất lượng tự động, năng lực con người và hậu quả của lỗi.

### 3.5. Ví dụ so sánh

| Chính sách | Coverage | Referral rate | Selective risk | Số mẫu tự động (N=1.000) |
|---|---:|---:|---:|---:|
| A | 95% | 5% | 8% | 950 |
| B | 80% | 20% | 3% | 800 |
| C | 60% | 40% | 1.5% | 600 |

Các số liệu chỉ minh họa. Chính sách C có selective risk thấp nhất nhưng chuyển 400 mẫu cho con người. Nếu năng lực chỉ 150 mẫu, chính sách C không thể vận hành như thiết kế. Cần đánh giá đồng thời cả chất lượng và referral workload.

## 4. Risk-coverage curve

Risk-coverage curve biểu diễn selective risk khi thay đổi mức coverage. Nó cho thấy mô hình có thể giảm lỗi bao nhiêu khi chỉ tự xử lý phần đầu vào mà nó đánh giá là đáng tin cậy nhất.

### 4.1. Xây dựng đường cong

Giả sử mô hình tạo confidence \(q(x)\). Với mỗi threshold \(\tau\), chấp nhận mẫu nếu:

\[
g_\tau(x)=\mathbf{1}[q(x)\geq\tau].
\]

Khi tăng \(\tau\), số mẫu được chấp nhận thường giảm. Với mỗi ngưỡng, tính coverage và selective risk trên validation. Vẽ risk theo coverage để quan sát đánh đổi.

### 4.2. Diễn giải đường cong

Một đường cong tốt thường có risk thấp ở coverage cao hơn so với baseline. Nếu muốn risk rất thấp, có thể phải giảm coverage đáng kể.

Đường cong có thể dao động do tập validation hữu hạn, điểm confidence trùng nhau hoặc số mẫu nhỏ. Không nên xem từng đoạn nhỏ là cải thiện chắc chắn nếu khoảng bất định lớn.

### 4.3. Chọn theo risk mục tiêu

Nếu chính sách yêu cầu lỗi tự động không vượt quá \(r_{max}\), có thể chọn coverage lớn nhất thỏa:

\[
\max_{\tau} Coverage(\tau)
\]

với điều kiện:

\[
R_{sel}(\tau)\leq r_{max}.
\]

Risk mục tiêu phải dựa trên mức độ nghiêm trọng, không chỉ là một con số thuận tiện. Với các loại lỗi có chi phí khác nhau, dùng loss có trọng số hoặc ràng buộc riêng theo loại lỗi.

### 4.4. Chọn theo coverage mục tiêu

Nếu con người chỉ có thể nhận tối đa một tỷ lệ referral, có thể đặt:

\[
Coverage\geq c_{min}.
\]

Sau đó chọn threshold có selective risk thấp nhất trong các cấu hình thỏa coverage và các guardrail khác. Cần nhớ coverage trên validation có thể khác thực tế khi phân phối score hoặc prevalence thay đổi.

### 4.5. AURC và so sánh mô hình

Area Under the Risk-Coverage Curve (AURC) tổng hợp risk trên nhiều mức coverage. Theo quy ước thông dụng, AURC thấp hơn biểu thị risk thấp hơn trên phạm vi coverage được tích phân. Khi so sánh, cần dùng cùng định nghĩa, cùng miền coverage và cùng loss.

AURC không thay thế điểm vận hành thực tế. Hai mô hình có AURC tương tự vẫn có thể khác nhau tại coverage mà doanh nghiệp cần, vì vậy hãy báo thêm risk tại coverage mục tiêu hoặc coverage tại risk mục tiêu.


## 5. Tín hiệu dùng để quyết định abstain

Selective prediction cần một tín hiệu cho biết khi nào mô hình nên tự xử lý. Tín hiệu này có thể đến từ xác suất dự đoán, khoảng cách giữa các lớp, mức bất đồng giữa nhiều mô hình hoặc phát hiện dữ liệu ngoài phạm vi.

Không có một tín hiệu duy nhất luôn phản ánh đúng độ tin cậy. Cần kiểm tra khả năng dự báo lỗi của tín hiệu trên validation và theo từng nhóm dữ liệu.

### 5.1. Maximum class probability

Với bộ phân loại tạo xác suất \(p_k(x)\) cho lớp \(k\), confidence thường được lấy là:

\[
q(x)=\max_k p_k(x).
\]

Quy tắc đơn giản:

\[
g_\tau(x)=\mathbf{1}[q(x)\geq\tau].
\]

Ví dụ, nếu xác suất các lớp là [0.82, 0.12, 0.06], confidence là 0.82. Nếu threshold là 0.90, mô hình abstain.

Cách này dễ triển khai nhưng chỉ đáng tin khi xác suất có ý nghĩa phù hợp. Mô hình neural có thể rất tự tin trên dữ liệu sai phân phối hoặc mẫu khó.

### 5.2. Margin giữa hai lớp cao nhất

Gọi \(p_{(1)}\) và \(p_{(2)}\) là hai xác suất lớn nhất:

\[
Margin(x)=p_{(1)}(x)-p_{(2)}(x).
\]

Margin nhỏ cho thấy hai lớp dẫn đầu gần nhau. Ví dụ [0.48, 0.45, 0.07] có margin 0.03, trong khi [0.85, 0.10, 0.05] có margin 0.75.

Margin có thể hữu ích khi sự nhầm lẫn tập trung giữa các lớp gần nhau. Nhưng margin cũng phụ thuộc chất lượng score và không trực tiếp đo xác suất sai.

### 5.3. Predictive entropy

Entropy của phân phối dự đoán:

\[
H(p(x))=-\sum_{k=1}^{K}p_k(x)\log p_k(x).
\]

Entropy cao khi xác suất phân bố tương đối đều giữa nhiều lớp. Có thể dùng entropy thấp làm điều kiện chấp nhận tự động.

Với số lớp khác nhau, entropy tối đa thay đổi theo \(K\). Có thể chuẩn hóa bằng \(\log K\) khi cần so sánh, nhưng chuẩn hóa không biến entropy thành xác suất lỗi.

### 5.4. Ensemble disagreement

Nếu nhiều mô hình hoặc nhiều lần forward pass đưa ra dự đoán khác nhau, mức bất đồng có thể là tín hiệu cho thấy mô hình chưa ổn định.

Một số cách đo:

- Tỷ lệ các mô hình không đồng ý với nhãn đa số;
- Phương sai xác suất dự đoán giữa các mô hình;
- Entropy của phân phối nhãn dự đoán;
- Mutual information trong một số mô hình Bayesian/Monte Carlo dropout.

Ensemble disagreement thường liên quan đến bất định do thiếu kiến thức hoặc độ nhạy của mô hình. Nhưng các mô hình có thể cùng sai theo một cách, nên đồng thuận không bảo đảm đúng.

### 5.5. Out-of-distribution (OOD) và novelty

Một mẫu có thể không giống dữ liệu huấn luyện dù confidence của classifier cao. OOD detection cố gắng phát hiện đầu vào nằm ngoài phân phối hoặc phạm vi mà hệ thống đã được kiểm chứng.

Tín hiệu có thể gồm:

- Khoảng cách tới dữ liệu huấn luyện trong embedding space;
- Density hoặc likelihood score;
- Reconstruction error của mô hình biểu diễn;
- Feature range violation;
- Novelty detector;
- Cảnh báo schema hoặc nguồn dữ liệu chưa được hỗ trợ.

OOD detection là bài toán riêng và không hoàn hảo. Một mẫu OOD có thể không bị phát hiện; một mẫu hợp lệ nhưng hiếm cũng có thể bị gắn cờ. Cần đánh giá false alarm và miss của bộ phát hiện OOD.

### 5.6. Thiếu dữ liệu và kiểm tra quy tắc

Không phải mọi trường hợp cần referral đều phải dựa vào confidence. Có thể chuyển tiếp khi:

- Feature bắt buộc bị thiếu;
- Đầu vào lỗi định dạng hoặc không qua kiểm tra chất lượng;
- Các trường mâu thuẫn nhau;
- Đầu vào nằm ngoài giới hạn nghiệp vụ;
- Hệ thống hoặc nguồn dữ liệu chưa được phê duyệt;
- Quy tắc chính sách yêu cầu con người quyết định.

Những điều kiện này thường dễ giải thích hơn một ngưỡng xác suất và nên được xử lý như các lý do referral riêng.

## 6. Các loại bất định và điều mô hình có thể biết

Phân biệt các nguồn bất định giúp chọn hành động phù hợp. Tuy nhiên, việc phân tách chính xác các thành phần này phụ thuộc mô hình và giả định.

### 6.1. Aleatoric uncertainty

Aleatoric uncertainty là bất định vốn có trong dữ liệu hoặc quá trình sinh dữ liệu. Ví dụ, hai lớp có biểu hiện chồng lấn thật, ảnh quá mờ hoặc một câu văn có nhiều cách diễn giải hợp lý.

Thu thập thêm các mẫu tương tự không nhất thiết loại bỏ được loại bất định này. Có thể cần thêm thông tin đầu vào, quy trình đo tốt hơn hoặc chuyên gia xem xét.

### 6.2. Epistemic uncertainty

Epistemic uncertainty liên quan đến giới hạn hiểu biết của mô hình do dữ liệu huấn luyện chưa đủ hoặc mô hình chưa nắm bắt tốt vùng đó. Thêm dữ liệu đại diện hoặc cải thiện mô hình có thể giảm loại bất định này.

Ensemble disagreement hoặc Bayesian approximations đôi khi được dùng làm tín hiệu gần đúng cho epistemic uncertainty, nhưng không nên coi chúng là phép đo tuyệt đối.

### 6.3. Confidence không đồng nhất với uncertainty đã hiệu chỉnh

Một mô hình có thể trả xác suất 0.99 nhưng sai trên nhiều mẫu. Điều đó có thể xảy ra do overfitting, label noise, shift hoặc xác suất không calibration.

Cần kiểm tra reliability diagram, Brier score/log loss và tỷ lệ lỗi theo các bin confidence. Đặc biệt, kiểm tra riêng nhóm được tự động chấp nhận: calibration tổng thể tốt không bảo đảm selective risk thấp ở nhóm đó.

### 6.4. Bất định có thể thay đổi theo nhóm

Một mô hình có thể rất ổn định với dữ liệu từ một nguồn nhưng thường abstain với dữ liệu từ nguồn khác. Cần báo coverage và selective risk theo nhóm, đồng thời kiểm tra xem khác biệt có do chất lượng đầu vào, sampling, nhãn hoặc thiếu dữ liệu đại diện hay không.

### 6.5. Kết hợp nhiều tín hiệu

Một chính sách có thể dùng nhiều điều kiện:

\[
Accept(x)=
[q(x)\geq\tau_q]
\land[Margin(x)\geq\tau_m]
\land[OOD(x)\leq\tau_o]
\land[Quality(x)=valid].
\]

Ví dụ, chỉ tự động xử lý khi confidence đủ cao, margin đủ lớn, không bị gắn cờ OOD và dữ liệu qua kiểm tra chất lượng.

Mỗi điều kiện làm giảm coverage; cần đo mức giảm và lợi ích về risk. Không thêm nhiều rule chỉ vì chúng có vẻ thận trọng nếu chưa đánh giá tác động và độ ổn định.

## 7. Calibration và lựa chọn threshold abstain

Threshold confidence nên được lựa chọn bằng dữ liệu validation độc lập. Nếu hệ thống dựa trên xác suất, calibration giúp xác suất phản ánh tần suất đúng trung bình; nhưng calibration không tự động bảo đảm risk thấp trong nhóm được chấp nhận.

### 7.1. Kiểm tra calibration

Một mô hình được calibration tốt nếu trong các mẫu có xác suất dự đoán gần \(p\), tỷ lệ positive thực tế xấp xỉ \(p\).

Có thể dùng:

- Reliability diagram;
- Brier score;
- Log loss;
- Expected calibration error (ECE), với lưu ý kết quả phụ thuộc cách chia bins.

ECE là chỉ số tóm tắt có thể che giấu sai lệch cục bộ và phụ thuộc số lượng/kích thước bins. Không dùng một ECE thấp làm bằng chứng duy nhất rằng mọi nhóm đều calibration tốt.

### 7.2. Calibration theo vùng được chấp nhận

Nếu chỉ tự động xử lý mẫu có confidence trên 0.9, cần kiểm tra tỷ lệ đúng của chính vùng confidence đó. Có thể chia confidence thành bins, tính accuracy và support cho từng bin, sau đó xem riêng nhóm trên threshold.

Nếu mô hình chỉ calibration tốt tổng thể nhưng overconfident ở vùng được chấp nhận, selective policy sẽ không đạt risk mục tiêu.

### 7.3. Chọn threshold theo risk mục tiêu

Trên validation:

1. Tính confidence hoặc tín hiệu lựa chọn cho mỗi mẫu;
2. Thử các threshold ứng viên;
3. Tính coverage và selective risk;
4. Tính referral rate và số mẫu cần review;
5. Loại các threshold không đạt risk, coverage hoặc capacity guardrail;
6. Chọn threshold phù hợp với chính sách;
7. Khóa threshold trước khi mở test.

Nếu risk mục tiêu không thể đạt với coverage cần thiết, cần cải thiện mô hình, dữ liệu hoặc năng lực review thay vì che giấu đánh đổi.

### 7.4. Threshold toàn cục và threshold theo nhóm

Threshold toàn cục dễ vận hành và giải thích, nhưng các nhóm có thể có calibration hoặc độ khó khác nhau. Threshold theo nhóm có thể cải thiện một số metric nhưng cũng tạo ra các quyết định khác nhau giữa nhóm và có thể phát sinh rủi ro công bằng, pháp lý hoặc chính sách.

Không tự động đặt threshold riêng theo thuộc tính nhạy cảm. Mọi chính sách theo nhóm cần được đánh giá tác động, có căn cứ hợp lệ, minh bạch và được phê duyệt theo governance phù hợp. Trước tiên hãy kiểm tra chất lượng dữ liệu, coverage, risk và cơ hội cải thiện mô hình trên toàn hệ thống.


## 8. Conformal prediction và prediction sets

Conformal prediction tạo một tập nhãn có thể chứa nhãn thật với mức coverage được kiểm soát dưới các giả định nhất định. Thay vì chỉ trả một lớp, mô hình trả về một tập ứng viên:

\[
\Gamma_\alpha(x)\subseteq\mathcal{Y}.
\]

Nếu tập chỉ có một nhãn, hệ thống có thể cân nhắc tự động chấp nhận. Nếu tập rỗng hoặc có nhiều nhãn, hệ thống có thể abstain hoặc chuyển con người.

### 8.1. Quy tắc singleton

Một chính sách đơn giản:

\[
g(x)=\mathbf{1}[|\Gamma_\alpha(x)|=1].
\]

- \(|\Gamma_\alpha(x)|=1\): có một nhãn ứng viên;
- \(|\Gamma_\alpha(x)|>1\): nhiều nhãn còn phù hợp;
- \(|\Gamma_\alpha(x)|=0\): không có nhãn nào được tập dự đoán giữ lại, cần xử lý theo chính sách an toàn.

Prediction set không phải confidence score thông thường. Kích thước tập phản ánh mức độ mơ hồ theo quy tắc conformal đã xây dựng.

### 8.2. Split conformal ở mức khái quát

Một quy trình split conformal thường gồm:

1. Chia dữ liệu thành training set và calibration set;
2. Fit mô hình dự đoán trên training set;
3. Tính nonconformity score cho từng mẫu calibration;
4. Chọn quantile theo mức \(\alpha\);
5. Tạo prediction set cho mẫu mới bằng ngưỡng đã tính.

Với classification, nonconformity có thể dựa trên \(1-\hat p_y(x)\), trong đó \(\hat p_y(x)\) là xác suất mô hình gán cho nhãn thật. Có nhiều biến thể conformal với cách tính score và prediction set khác nhau.

### 8.3. Bảo đảm marginal coverage có điều kiện

Dưới giả định exchangeability giữa calibration examples và mẫu tương lai, conformal prediction có thể cung cấp bảo đảm coverage biên:

\[
P(Y\in\Gamma_\alpha(X))\geq1-\alpha
\]

theo quy trình và hiệu chỉnh hữu hạn mẫu tương ứng.

Bảo đảm này là marginal trên phân phối mục tiêu, không có nghĩa mọi nhóm con đều đạt coverage \(1-\alpha\). Nó cũng không tự động còn đúng khi có distribution shift hoặc cách lấy mẫu không đáp ứng giả định exchangeability.

### 8.4. Coverage của prediction set không phải selective accuracy

Nếu hệ thống chỉ tự động chấp nhận khi prediction set có đúng một nhãn, bảo đảm marginal coverage của conformal không đồng nghĩa lỗi trong nhóm singleton được chấp nhận không vượt quá \(\alpha\).

Khi điều kiện hóa vào sự kiện \(|\Gamma_\alpha(X)|=1\), tỷ lệ lỗi có thể khác mức lỗi biên. Cần đo selective risk thực tế trên validation/test cho chính nhóm singleton.

### 8.5. Kích thước tập và năng lực review

Prediction set có nhiều nhãn có thể được gửi cho người duyệt cùng với các ứng viên và bằng chứng. Tuy nhiên, nếu tập quá lớn hoặc không cung cấp ngữ cảnh hữu ích, nó có thể làm tăng thời gian xử lý.

Nên theo dõi phân phối kích thước prediction set, coverage singleton, referral rate, selective risk và thời gian người duyệt cần để giải quyết từng loại trường hợp.

## 9. Thiết kế quy trình chuyển cho con người

Human review cần được thiết kế như một thành phần của hệ thống. Mục tiêu là đưa đúng trường hợp đến đúng người, với đủ bằng chứng và thời hạn phù hợp.

### 9.1. Những lý do referral có thể có

Một mẫu có thể được chuyển duyệt vì:

- Confidence dưới threshold;
- Margin nhỏ hoặc entropy cao;
- Ensemble disagreement lớn;
- Bị gắn cờ OOD;
- Prediction set có nhiều nhãn;
- Feature quan trọng bị thiếu;
- Các quy tắc nghiệp vụ mâu thuẫn;
- Mức độ tác động cao nên chính sách yêu cầu con người phê duyệt;
- Mô hình hoặc nguồn dữ liệu chưa được xác thực cho loại đầu vào này.

Nên lưu reason code riêng cho từng lý do. Nếu chỉ lưu một cờ “uncertain”, khó phân tích vì sao referral tăng và cần cải thiện ở đâu.

### 9.2. Cung cấp bằng chứng cho người duyệt

Một referral packet có thể gồm:

- Dữ liệu đầu vào gốc và nguồn;
- Nhãn/score dự đoán cùng mức confidence;
- Các lớp ứng viên hoặc prediction set;
- Feature thiếu, cảnh báo OOD hoặc rule conflict;
- Bằng chứng liên quan có thể kiểm chứng;
- Lịch sử cần thiết theo quyền truy cập;
- Hướng dẫn quyết định và tiêu chí chuyển cấp.

Không chỉ hiển thị score rồi yêu cầu người duyệt đoán. Bằng chứng cần dễ kiểm tra, có nguồn gốc và không gây anchoring quá mức.

### 9.3. Giảm automation bias

Người duyệt có thể bị ảnh hưởng bởi gợi ý của mô hình, đặc biệt khi score hiển thị với độ chính xác giả tạo. Một số biện pháp:

- Phân biệt rõ score là ước lượng, không phải xác suất chắc chắn;
- Hiển thị lý do referral và giới hạn của mô hình;
- Cho phép người duyệt xem dữ liệu gốc;
- Với mẫu dùng audit chất lượng, có thể thử đánh giá độc lập trước khi xem dự đoán;
- Thực hiện double review trên một mẫu con;
- Theo dõi tỷ lệ override và chất lượng override.

Không phải mọi trường hợp đều cần ẩn dự đoán khỏi người duyệt; thiết kế phụ thuộc rủi ro, quy trình và khả năng kiểm chứng.

### 9.4. Quy tắc quyết định của người duyệt

Người duyệt cần biết có thể:

- Chấp nhận dự đoán mô hình;
- Chọn nhãn khác;
- Yêu cầu thêm thông tin;
- Chuyển chuyên gia cấp cao;
- Đánh dấu không thể kết luận;
- Từ chối xử lý nếu ngoài phạm vi.

Các trạng thái phải được định nghĩa nhất quán để có thể đo hiệu quả và phân tích nguyên nhân.

### 9.5. Escalation và double review

Các trường hợp có rủi ro cao, bất đồng giữa người duyệt hoặc tác động khó đảo ngược có thể cần hai người đánh giá hoặc chuyên gia cấp cao. Quy tắc escalation nên dựa trên mức độ tác động, độ phức tạp và chính sách, không chỉ dựa trên confidence thấp.

Double review làm tăng thời gian và chi phí; cần áp dụng có mục tiêu và đo lợi ích về giảm lỗi.

### 9.6. Ghi nhận kết quả và lý do

Lưu ít nhất:

- Sample/case ID;
- Model version và score;
- Reason code referral;
- Thời điểm đưa vào queue;
- Thời điểm bắt đầu/kết thúc review;
- Người hoặc nhóm xử lý;
- Quyết định cuối và lý do;
- Có yêu cầu bổ sung hoặc escalation không;
- Kết quả audit hoặc sửa nhãn sau đó.

Dữ liệu log phải tuân thủ chính sách bảo mật, phân quyền và thời hạn lưu trữ.

## 10. Năng lực hàng đợi và SLA của human review

Selective prediction giảm số quyết định tự động nhưng tăng số tác vụ con người. Nếu referral rate vượt năng lực, backlog tăng và thời gian chờ có thể làm mất giá trị của quyết định.

### 10.1. Tính số referral dự kiến

Với \(N\) mẫu trong một kỳ và coverage \(c\):

\[
N_{auto}=Nc,\qquad N_{ref}=N(1-c).
\]

Nếu mỗi referral cần trung bình \(t\) phút và có \(R\) người, mỗi người có \(H\) giờ hữu ích, tỷ lệ dành cho queue là \(u\), năng lực lý thuyết:

\[
C=\frac{R\cdot H\cdot60\cdot u}{t}.
\]

Cần có buffer cho ca phức tạp, họp, chuyển cấp và biến động volume. Không nên đặt referral rate tối đa bằng đúng năng lực trung bình.

### 10.2. Backlog và thời gian chờ

Gọi \(B_t\) là backlog đầu kỳ, \(A_t\) là số referral mới và \(D_t\) là số case được giải quyết:

\[
B_{t+1}=\max(0,B_t+A_t-D_t).
\]

Nếu arrival rate liên tục cao hơn service rate, backlog tăng. Trong thực tế, thời gian chờ còn phụ thuộc độ biến động, ưu tiên, số queue và thời gian xử lý không đồng nhất.

### 10.3. SLA và ưu tiên

Có thể định nghĩa SLA theo mức độ rủi ro:

- Case nguy cơ cao: review nhanh và escalation;
- Case thông thường: xử lý theo thứ tự hoặc batch;
- Case thiếu dữ liệu: yêu cầu bổ sung;
- Case ngoài phạm vi: chuyển nhóm chuyên môn phù hợp.

Cần báo tỷ lệ đúng SLA theo nhóm, không chỉ thời gian xử lý trung bình toàn bộ queue.

### 10.4. Khi referral vượt capacity

Cần có fallback đã thiết kế trước:

- Tạm dừng tự động hóa đối với nhóm rủi ro cao;
- Ưu tiên case theo mức tác động và thời hạn;
- Chuyển đến nhóm review dự phòng đã được đào tạo;
- Yêu cầu thêm dữ liệu hoặc trì hoãn quyết định nếu an toàn;
- Thông báo rõ phần backlog chưa được xử lý;
- Ghi nhận ảnh hưởng tới coverage và SLA.

Không nên âm thầm loại bỏ referral hoặc tự động chấp nhận các trường hợp chưa được review chỉ để làm queue giảm.

### 10.5. Ưu tiên case trong hàng đợi

Không nên xếp hàng chỉ theo độ bất định. Một mẫu rất mơ hồ nhưng ít tác động có thể ít khẩn cấp hơn một mẫu có độ bất định vừa phải nhưng nếu xử lý trễ sẽ gây hậu quả lớn.

Có thể xác định thứ tự review dựa trên ba chiều:

- **Mức bất định:** mô hình không đủ cơ sở tự xử lý đến đâu;
- **Mức tác động:** hậu quả nếu quyết định sai hoặc không hành động;
- **Độ khẩn cấp:** thời hạn xử lý và mức độ suy giảm giá trị khi chờ.

Quy tắc ưu tiên phải có giải thích, kiểm tra tác động theo nhóm và không dùng thuộc tính nhạy cảm làm proxy tùy tiện. Theo dõi thời gian chờ theo từng mức ưu tiên để bảo đảm nhóm ít được ưu tiên không bị tồn đọng vô thời hạn.


## 11. Đánh giá toàn bộ hệ thống người-máy

Selective risk chỉ đo lỗi trên phần mô hình tự xử lý. Nếu referral được chuyển cho con người, cần đo kết quả cuối cùng sau cả hai nhánh.

### 11.1. Người duyệt không phải oracle hoàn hảo

Người duyệt có thể sai do:

- Thiếu thông tin hoặc dữ liệu gốc không rõ;
- Mệt mỏi khi queue quá tải;
- Áp lực SLA;
- Thiên kiến xác nhận hoặc automation bias;
- Khác biệt kinh nghiệm và chuyên môn;
- Hướng dẫn không nhất quán;
- Nhãn tham chiếu vốn có mơ hồ.

Vì vậy, không thể giả định mọi referral đều được giải quyết đúng 100%.

### 11.2. End-to-end risk

Nếu mọi mẫu được tự động xử lý hoặc được con người xử lý xong, và dùng cùng một loss, risk toàn hệ thống có thể phân rã:

\[
R_{system}
=
cR_{auto}
+(1-c)R_{human},
\]

trong đó:

- \(c\) là coverage tự động;
- \(R_{auto}\) là risk trên phần mô hình tự xử lý;
- \(R_{human}\) là risk trên phần referral sau quyết định của con người.

Đây là công thức trung bình có điều kiện, giả định mọi referral đều được xử lý và loss có cùng định nghĩa. Nếu có case chưa xử lý, cần báo riêng tỷ lệ unresolved và không được loại chúng khỏi báo cáo mà không giải thích.

### 11.3. Thêm chi phí thời gian và vận hành

Nếu referral gây trễ, có thể đánh giá tổng chi phí:

\[
Cost_{system}
=
cC_{auto}
+(1-c)C_{review}
+C_{delay}
+C_{unresolved}.
\]

Các thành phần phải được định nghĩa theo nghiệp vụ, tránh đếm trùng chi phí. Với quyết định y tế, tài chính hoặc an toàn, thời gian chờ có thể ảnh hưởng trực tiếp đến hậu quả; không nên chỉ đo accuracy cuối cùng.

### 11.4. Các metric đầu-cuối

Nên báo cáo ít nhất:

- Coverage tự động;
- Selective risk trên nhánh tự động;
- Referral rate;
- Tỷ lệ referral được giải quyết;
- Human error rate trên case được review;
- End-to-end error/risk trên case đã có kết quả;
- Tỷ lệ unresolved hoặc chuyển cấp;
- Median/P90 review time;
- Backlog và tỷ lệ đáp ứng SLA;
- Chi phí hoặc tác động theo loại lỗi.

### 11.5. Đánh giá chất lượng người duyệt

Có thể lấy mẫu một phần case để double review hoặc adjudication. Theo dõi:

- Tỷ lệ đồng thuận giữa người duyệt;
- Tỷ lệ override so với gợi ý mô hình;
- Tỷ lệ quyết định bị sửa sau audit;
- Sai số theo loại case và người/nhóm xử lý;
- Tác động của thời gian xử lý đến chất lượng;
- Mức nhất quán khi áp dụng rubric.

Cohen's kappa hoặc các chỉ số đồng thuận khác có thể hỗ trợ, nhưng cần xem prevalence, số người đánh giá và loại nhãn. Đồng thuận cao không tự động có nghĩa quyết định đúng nếu cả hai người cùng dùng một quy tắc sai.

## 12. Công bằng trong selective prediction và human referral

Selective prediction có thể giảm lỗi tự động nhưng đồng thời tạo ra chênh lệch về ai được mô hình phục vụ tự động và ai phải chờ con người.

### 12.1. Coverage theo nhóm

Với nhóm \(a\), tính:

\[
Coverage_a=P(g(X)=1\mid A=a).
\]

Nếu một nhóm có coverage thấp hơn nhiều, nhóm đó có thể phải chịu nhiều referral hơn, thời gian chờ dài hơn hoặc chi phí tiếp cận cao hơn.

Chênh lệch coverage không tự động chứng minh phân biệt đối xử, nhưng là tín hiệu cần điều tra về chất lượng dữ liệu, mức độ đại diện, feature, ngưỡng và quy trình review.

### 12.2. Selective risk theo nhóm

Cần tính:

\[
R_{sel,a}
=
E[L(f(X),Y)\mid g(X)=1,A=a].
\]

Một mô hình có risk thấp tổng thể vẫn có thể có selective risk cao ở một nhóm. Cũng cần xem support và khoảng bất định của từng nhóm; không xếp hạng nhóm nhỏ chỉ bằng tỷ lệ điểm.

### 12.3. Referral không đồng nghĩa với đối xử công bằng

Chuyển nhiều trường hợp của một nhóm cho con người có thể giúp tránh quyết định tự động sai, nhưng cũng có thể gây:

- Thời gian chờ lâu hơn;
- Chi phí hoặc thủ tục bổ sung;
- Quyết định con người kém nhất quán;
- Tỷ lệ bị từ chối hoặc escalation cao hơn;
- Khó tiếp cận dịch vụ hơn.

Do đó, đánh giá công bằng cần theo dõi cả nhánh tự động và nhánh con người.

### 12.4. Metric cần xem theo nhóm

Có thể báo cáo:

| Nhóm chỉ số | Câu hỏi |
|---|---|
| Coverage/referral rate | Nhóm nào được tự động xử lý ít hơn? |
| Selective risk | Trong phần tự động, nhóm nào có lỗi cao hơn? |
| Human review risk | Người duyệt có quyết định sai khác nhau giữa các nhóm không? |
| Review time/SLA | Nhóm nào chờ lâu hơn hoặc trễ SLA nhiều hơn? |
| Escalation/override | Nhóm nào thường bị chuyển cấp hoặc bị sửa quyết định? |
| End-to-end outcome | Kết quả cuối cùng khác nhau thế nào giữa các nhóm? |

### 12.5. Nguyên nhân chênh lệch

Khi phát hiện chênh lệch, kiểm tra:

- Mức độ đại diện của dữ liệu huấn luyện;
- Chất lượng đo lường và missingness;
- Nhãn có nhất quán giữa các nhóm không;
- Calibration và selective risk;
- Tỷ lệ OOD hoặc dữ liệu ngoài phạm vi;
- Quy tắc referral và thứ tự queue;
- Năng lực chuyên môn của nhóm review;
- Thời gian chờ và cơ hội cung cấp thông tin bổ sung.

Không vội sửa threshold theo nhóm trước khi xác minh nguyên nhân và đánh giá tác động pháp lý, đạo đức, chính sách.

### 12.6. Không có một metric fairness duy nhất

Coverage parity, equalized error rates, calibration và thời gian review đo những khía cạnh khác nhau. Chúng có thể xung đột khi prevalence hoặc cấu trúc dữ liệu giữa các nhóm khác nhau.

Cần chọn tiêu chí dựa trên mục tiêu, tác động và quy định áp dụng; công khai trade-off thay vì tuyên bố một chỉ số duy nhất chứng minh hệ thống công bằng.

## 13. Selective labels và thiên lệch từ dữ liệu referral

Một vấn đề dễ bị bỏ qua là nhãn thật thường chỉ được quan sát cho những trường hợp đã được review hoặc đã có hành động tiếp theo.

### 13.1. Selective-label bias

Nếu chỉ các mẫu mô hình abstain mới được con người đánh giá, ta có nhãn cho nhóm referral nhưng thiếu nhãn ở nhóm mô hình tự động chấp nhận. Khi đó không thể ước lượng selective risk của nhánh tự động từ dữ liệu review referral.

Tương tự, nếu chỉ điều tra các giao dịch bị gắn cờ, ta không biết đầy đủ số gian lận nằm trong nhóm không bị gắn cờ.

### 13.2. Audit ngẫu nhiên một phần nhóm tự động

Một giải pháp là lấy mẫu ngẫu nhiên một tỷ lệ nhỏ từ nhóm được tự động chấp nhận để review độc lập. Nhờ vậy, có thể ước lượng lỗi của nhánh auto.

Cần ghi xác suất lấy mẫu và thiết kế audit sao cho các nhóm quan trọng đều có cơ hội được kiểm tra. Nếu dùng sampling weights, cần tính metric theo thiết kế lấy mẫu phù hợp.

### 13.3. Không chỉ audit các trường hợp confidence thấp

Nếu chỉ review những mẫu confidence thấp, hệ thống sẽ biết nhiều về vùng khó nhưng ít biết về vùng confidence cao. Các lỗi overconfident có thể không được phát hiện.

Nên audit ngẫu nhiên một phần nhóm auto-accepted, đồng thời có thể lấy mẫu tăng cường các trường hợp rủi ro cao hoặc OOD. Phải phân biệt mẫu audit ngẫu nhiên với mẫu được chọn có chủ đích khi ước lượng metric.

### 13.4. Feedback loop

Nếu nhãn review được dùng để huấn luyện lại, mô hình có thể chỉ học từ những loại case mà phiên bản trước đã chuyển cho con người. Các nhóm thường được auto-accept có thể tiếp tục thiếu nhãn.

Cần duy trì quy trình audit, quản lý sampling probabilities, theo dõi coverage theo nhóm và ghi rõ nguồn nhãn. Không xem quyết định review là ground truth tuyệt đối nếu quy trình người duyệt chưa được kiểm tra.

### 13.5. Phân biệt quyết định review và nhãn sự thật

Người duyệt có thể đưa ra quyết định vận hành như “chấp nhận hồ sơ”, “cần bổ sung” hoặc “chuyển cấp”. Các trạng thái này không phải lúc nào cũng tương đương nhãn target dùng để huấn luyện.

Cần định nghĩa riêng outcome vận hành, adjudicated label và target model. Nếu trộn chúng, mô hình có thể học cách tái tạo quyết định trước đây thay vì dự đoán kết quả cần quan tâm.


## 14. Ví dụ Python: chọn coverage dưới giới hạn selective risk

Ví dụ dùng Logistic Regression để phân loại dữ liệu tổng hợp. Mô hình được fit trên train, threshold confidence được chọn trên validation sao cho selective risk không vượt mức đặt trước và referral count không vượt năng lực review. Test chỉ đánh giá chính sách đã khóa.

```python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=6000,
    n_features=16,
    n_informative=7,
    n_redundant=3,
    weights=[0.85, 0.15],
    class_sep=0.9,
    random_state=42,
)

# Tách test lockbox trước khi fit hoặc chọn threshold.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=11,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    stratify=y_dev,
    random_state=17,
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000, random_state=23),
)
model.fit(X_train, y_train)

def selective_metrics(y_true, probabilities, threshold):
    classes = model.classes_
    predicted = classes[np.argmax(probabilities, axis=1)]
    confidence = np.max(probabilities, axis=1)
    accepted = confidence >= threshold

    coverage = float(np.mean(accepted))
    referral_rate = 1.0 - coverage

    if accepted.any():
        selective_risk = float(
            np.mean(predicted[accepted] != y_true[accepted])
        )
    else:
        selective_risk = float("nan")

    return {
        "coverage": coverage,
        "referral_rate": referral_rate,
        "selective_risk": selective_risk,
        "auto_count": int(accepted.sum()),
        "referral_count": int((~accepted).sum()),
        "accepted_mask": accepted,
        "predicted": predicted,
    }

valid_probabilities = model.predict_proba(X_valid)

max_selective_risk = 0.05
max_referrals = 180

candidates = []

confidence_values = np.max(valid_probabilities, axis=1)

for threshold in np.unique(confidence_values):
    result = selective_metrics(
        y_valid,
        valid_probabilities,
        threshold,
    )

    risk = result["selective_risk"]
    if (
        np.isfinite(risk)
        and risk <= max_selective_risk
        and result["referral_count"] <= max_referrals
    ):
        candidates.append({
            "threshold": float(threshold),
            "coverage": result["coverage"],
            "risk": risk,
            "referrals": result["referral_count"],
        })

if not candidates:
    raise RuntimeError(
        "Không có threshold đáp ứng risk và review capacity. "
        "Cần xem lại mô hình, mục tiêu hoặc năng lực review."
    )

# Chọn coverage lớn nhất trong các chính sách khả thi.
selected = max(candidates, key=lambda item: item["coverage"])
selected_threshold = selected["threshold"]
print("Selected validation policy:", selected)

# Đánh giá test sau khi khóa threshold.
test_probabilities = model.predict_proba(X_test)
test_result = selective_metrics(
    y_test,
    test_probabilities,
    selected_threshold,
)

print({
    key: value
    for key, value in test_result.items()
    if key != "accepted_mask" and key != "predicted"
})
```

### 14.1. Giới hạn của ví dụ

- Confidence là maximum class probability; nó không tự động là xác suất đúng đã calibration;
- Risk mục tiêu và referral capacity chỉ là giả định minh họa;
- Test có thể có volume khác validation nên referral count có thể khác;
- Ví dụ dùng random split vì dữ liệu tổng hợp độc lập; dữ liệu theo khách hàng hoặc thời gian cần splitter tương ứng;
- Chọn threshold trên validation nhiều lần vẫn có thể thích nghi với validation; cần nested CV hoặc holdout mới nếu mức độ tuning lớn.

### 14.2. Tạo bảng risk-coverage trên validation

Đoạn code sau tạo các điểm risk-coverage từ cùng các xác suất validation. Có thể dùng bảng này để vẽ đường cong hoặc chọn threshold theo risk mục tiêu.

```python
import numpy as np

valid_predicted = model.classes_[
    np.argmax(valid_probabilities, axis=1)
]
valid_confidence = np.max(valid_probabilities, axis=1)

risk_coverage_rows = []

for threshold in np.unique(valid_confidence):
    accepted = valid_confidence >= threshold
    if not accepted.any():
        continue

    coverage = float(accepted.mean())
    risk = float(
        np.mean(valid_predicted[accepted] != y_valid[accepted])
    )

    risk_coverage_rows.append({
        "threshold": float(threshold),
        "coverage": coverage,
        "selective_risk": risk,
        "referral_rate": 1.0 - coverage,
    })

risk_coverage_rows.sort(key=lambda row: row["coverage"])
for row in risk_coverage_rows[::max(1, len(risk_coverage_rows) // 10)]:
    print(row)
```

Đây là bảng thực nghiệm trên validation; không có bảo đảm risk sẽ giữ nguyên trên dữ liệu tương lai. Nên thêm support và khoảng bất định cho từng điểm, đặc biệt ở coverage thấp.

## 15. Ví dụ Python: ghép quyết định tự động và human review

Đoạn code minh họa cách tính lỗi đầu-cuối khi có nhãn từ người duyệt cho các mẫu referral. Giá trị -1 biểu thị case chưa được giải quyết; không được tính chúng như dự đoán đúng hoặc loại bỏ mà không báo tỷ lệ unresolved.

Ví dụ này tiếp nối các biến được tạo ở mục 14.

```python
import numpy as np

test_predicted = test_result["predicted"]
auto_mask = test_result["accepted_mask"]
referral_mask = ~auto_mask

# Giả sử hệ thống nhận được nhãn review cho một phần referral.
# -1 nghĩa là chưa có quyết định cuối.
human_labels = np.full(len(y_test), -1, dtype=int)

# Trong hệ thống thật, các giá trị này đến từ quy trình review đã audit.
# Ở đây chỉ minh họa cấu trúc dữ liệu; không tự tạo nhãn người duyệt.
# Ví dụ: human_labels[reviewed_indices] = adjudicated_labels

system_prediction = np.full(len(y_test), -1, dtype=int)

# Nhánh tự động.
system_prediction[auto_mask] = test_predicted[auto_mask]

# Nhánh human chỉ ghi khi có kết quả review.
reviewed_mask = referral_mask & (human_labels != -1)
system_prediction[reviewed_mask] = human_labels[reviewed_mask]

resolved_mask = system_prediction != -1
unresolved_mask = ~resolved_mask

auto_risk = (
    np.mean(test_predicted[auto_mask] != y_test[auto_mask])
    if auto_mask.any()
    else np.nan
)

human_risk = (
    np.mean(human_labels[reviewed_mask] != y_test[reviewed_mask])
    if reviewed_mask.any()
    else np.nan
)

end_to_end_risk = (
    np.mean(system_prediction[resolved_mask] != y_test[resolved_mask])
    if resolved_mask.any()
    else np.nan
)

print({
    "auto_coverage": float(auto_mask.mean()),
    "referral_rate": float(referral_mask.mean()),
    "review_resolution_rate": (
        float(reviewed_mask.sum() / referral_mask.sum())
        if referral_mask.any()
        else float("nan")
    ),
    "auto_risk": float(auto_risk),
    "human_risk_on_reviewed": float(human_risk),
    "end_to_end_risk_on_resolved": float(end_to_end_risk),
    "unresolved_rate": float(unresolved_mask.mean()),
})
```

Khi dùng dữ liệu thực, chỉ so sánh human risk với ground truth đã được xác minh độc lập hoặc adjudication. Nếu chính quyết định của người duyệt được dùng làm ground truth, metric đo mức đồng thuận với người duyệt chứ không nhất thiết đo độ đúng thực tế.


## 16. Thiết kế đánh giá selective prediction

Đánh giá selective prediction phải dùng cùng một tập mẫu để so sánh các chính sách, đồng thời tách dữ liệu lựa chọn threshold khỏi dữ liệu báo cáo cuối.

### 16.1. Chia dữ liệu

Một quy trình thông thường:

1. Train: fit mô hình dự đoán và các bước preprocessing;
2. Validation: chọn tín hiệu bất định, threshold, conformal calibration hoặc quy tắc referral;
3. Test: đánh giá chính sách đã khóa;
4. Post-deployment audit: kiểm tra các mẫu auto-accepted và referral bằng nhãn trưởng thành.

Nếu dữ liệu theo người dùng, bệnh nhân, thiết bị hoặc thời gian, split phải giữ đúng đơn vị và hướng thời gian triển khai. Random split từng dòng có thể làm rò rỉ thực thể giữa train và test.

### 16.2. Metric cần báo cáo

Một báo cáo tối thiểu gồm:

| Nhóm | Metric |
|---|---|
| Tự động | Coverage, selective risk, selective accuracy |
| Referral | Referral rate, số case, reason code |
| Con người | Human error, override, escalation, unresolved |
| Đầu-cuối | End-to-end risk, tỷ lệ hoàn tất |
| Vận hành | Median/P90 review time, backlog, SLA |
| Độ tin cậy | Calibration, risk-coverage curve, AURC |
| Công bằng | Coverage/risk/referral time theo nhóm |

Không chỉ báo selective accuracy cao vì nó có thể đạt được bằng cách từ chối phần lớn mẫu.

### 16.3. So sánh với baseline không abstain

Cần so sánh ít nhất:

- Mô hình luôn dự đoán;
- Selective policy với một hoặc nhiều tín hiệu;
- Selective policy có human referral;
- Nếu phù hợp, chính sách hiện tại hoặc chuyên gia xử lý toàn bộ.

So sánh trên cùng mẫu và cùng target. Báo cả chất lượng lẫn lượng mẫu được xử lý tự động, chuyển review và chưa giải quyết.

### 16.4. Ước lượng độ bất định

Selective risk được tính trên số mẫu đã chấp nhận. Nếu coverage thấp, số mẫu tự động có thể nhỏ và risk estimate biến động.

Có thể dùng Wilson interval cho tỷ lệ lỗi hoặc bootstrap theo đơn vị độc lập phù hợp. Nếu nhiều mẫu thuộc cùng một người hoặc cùng một phiên, bootstrap theo entity/session thay vì từng hàng.

Referral rate và thời gian xử lý cũng có bất định. Với mục tiêu SLA, nên xem phân phối thời gian và tỷ lệ vượt deadline, không chỉ mean.

### 16.5. Chọn threshold và kiểm định cuối

Threshold có thể được thử nhiều lần trên validation. Khi số cấu hình lớn hoặc validation nhỏ, việc chọn threshold tốt nhất cũng có thể overfit validation.

Có thể dùng nested CV hoặc một holdout selection riêng trong development để đánh giá độ ổn định. Test lockbox chỉ được dùng sau khi đã khóa model, uncertainty score, threshold, referral rule và metric.

### 16.6. Phân tích lỗi của từng nhánh

Với nhánh auto:

- Sai lớp nào và trong điều kiện nào?
- Có lỗi confidence cao nhưng sai không?
- Có nhóm OOD bị chấp nhận nhầm không?
- Có slice nào có selective risk cao?

Với nhánh human:

- Người duyệt có đủ thông tin không?
- Loại case nào mất nhiều thời gian?
- Lỗi review có tập trung ở nhóm hoặc ca trực nào?
- Có nhiều bất đồng hoặc escalation không?
- Các trường hợp unresolved có đặc điểm gì?

Phân tích cả hai nhánh giúp xác định nên cải thiện mô hình, dữ liệu, quy tắc referral hay năng lực review.

## 17. Giám sát sau triển khai

Selective policy có thể thay đổi hành vi khi phân phối đầu vào, prevalence, nhân lực hoặc quy trình nghiệp vụ thay đổi.

### 17.1. Theo dõi coverage và referral rate

Theo dõi theo ngày/tuần:

- Coverage tổng;
- Referral rate;
- Referral count theo reason code;
- Coverage theo nhóm dữ liệu;
- Tỷ lệ OOD và missing;
- Tỷ lệ case bị chuyển cấp.

Coverage tăng bất thường có thể do confidence tăng hoặc rule thay đổi; coverage giảm có thể do drift, nguồn dữ liệu mới hoặc threshold không còn phù hợp.

### 17.2. Theo dõi risk khi nhãn đã trưởng thành

Khi có ground truth, tính selective risk và end-to-end risk theo cohort. Không dùng quyết định của reviewer như ground truth mà không có quy trình kiểm tra chất lượng nhãn.

Nếu nhãn đến trễ, cần label maturity window. Không so sánh cohort mới chưa đủ thời gian xác nhận với cohort cũ đã hoàn thiện.

### 17.3. Theo dõi hàng đợi

Theo dõi:

- Arrival rate của referral;
- Throughput;
- Backlog và tuổi của backlog;
- Median/P90/P95 review time;
- Tỷ lệ đáp ứng SLA;
- Human error và override;
- Phân bổ tải giữa reviewer/queue.

Nếu referral vượt năng lực, hệ thống có thể có selective risk thấp nhưng end-to-end risk cao do chờ lâu hoặc case không được giải quyết.

### 17.4. Theo dõi drift và OOD

Theo dõi thay đổi trong feature, embedding, confidence, margin, entropy, prediction set size và nguồn dữ liệu. OOD detector cũng cần đánh giá false positive và false negative khi nhãn có sẵn.

Không phải mọi thay đổi phân phối đều là lỗi; cần kết hợp cảnh báo với xác minh dữ liệu và nghiệp vụ.

### 17.5. Cập nhật chính sách

Khi cần thay threshold hoặc referral rule:

1. Thu thập dữ liệu mới có nhãn trưởng thành;
2. Phân tích coverage/risk và capacity theo nhóm;
3. Chọn chính sách mới trên development/validation;
4. Kiểm tra human workload, SLA và fairness;
5. Khóa phiên bản policy;
6. Xác nhận trên holdout độc lập hoặc cohort tương lai;
7. Theo dõi tác động sau triển khai.

Không chỉnh threshold trực tiếp theo test lockbox rồi tiếp tục dùng test đó để tuyên bố hiệu quả độc lập.


## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng confidence cao đồng nghĩa đúng | Overconfident error vẫn được tự động xử lý | Kiểm tra calibration và selective risk |
| Chọn threshold theo test | Test bị dùng để điều chỉnh policy | Chọn trên validation/OOF rồi khóa |
| Chỉ báo selective accuracy | Có thể đạt điểm cao bằng cách abstain gần hết | Báo coverage, referral rate và risk |
| Xem conformal marginal coverage là risk của singleton | Diễn giải sai bảo đảm thống kê | Đo lỗi có điều kiện trên nhóm được chấp nhận |
| Giả định OOD detector hoàn hảo | Mẫu ngoài phạm vi có thể lọt qua | Đánh giá false alarm/miss và kết hợp rule |
| Coi người duyệt là oracle | Bỏ qua human error và reviewer disagreement | Audit, double review và adjudication |
| Chỉ đo chất lượng nhánh tự động | Không thấy lỗi hoặc trễ ở nhánh referral | Đo end-to-end risk và SLA |
| Chỉ review các mẫu confidence thấp | Thiếu nhãn cho nhóm auto-accepted | Audit ngẫu nhiên nhóm tự động |
| Dùng decision của reviewer làm ground truth tuyệt đối | Học lại sai lệch hoặc inconsistency của reviewer | Tách operational decision và adjudicated label |
| Bỏ qua capacity của hàng đợi | Backlog tăng, case trễ hoặc unresolved | Ước lượng throughput và có buffer |
| Ưu tiên queue chỉ theo uncertainty | Case ít tác động có thể chiếm chỗ case khẩn cấp | Kết hợp uncertainty, impact và urgency |
| Dùng cùng threshold cho mọi loại tác động | Mức risk không phù hợp với hậu quả | Xác định risk policy theo loại quyết định |
| Không đo coverage theo nhóm | Referral burden có thể phân bổ không đều | Báo coverage, risk và review time theo nhóm |
| Chỉ xem average review time | Che giấu các case chờ rất lâu | Báo median, P90/P95 và SLA |
| Không lưu reason code | Không biết vì sao referral tăng | Ghi lý do abstain có cấu trúc |
| Thay đổi policy mà không versioning | Không tái lập được kết quả | Lưu model, threshold và policy version |

## 19. Quy trình triển khai selective prediction

Có thể áp dụng trình tự sau:

1. **Xác định rủi ro:** lỗi nào có thể chấp nhận tự động, lỗi nào cần người quyết định?
2. **Xác định nhãn và loss:** phân biệt loại sai lầm, mức độ tác động và đơn vị quyết định.
3. **Huấn luyện baseline:** xây dựng mô hình dự đoán và đánh giá calibration.
4. **Chọn uncertainty signal:** confidence, margin, entropy, ensemble, OOD hoặc rule chất lượng.
5. **Xây dựng selection rule:** threshold hoặc prediction-set rule có thể giải thích.
6. **Đánh giá risk-coverage:** tính coverage, selective risk, referral rate và support trên validation.
7. **Đặt capacity constraint:** xác định số referral, thời gian xử lý, buffer và SLA.
8. **Thiết kế human workflow:** packet bằng chứng, reason code, reviewer rubric và escalation.
9. **Kiểm tra fairness:** so sánh coverage, risk, review time và end-to-end outcome theo nhóm.
10. **Audit nhãn:** lấy mẫu cả nhánh tự động và nhánh referral để giảm selective-label bias.
11. **Khóa policy:** model version, uncertainty signal, threshold, routing và fallback.
12. **Đánh giá test:** dùng test độc lập sau khi khóa toàn bộ quyết định.
13. **Monitoring:** theo dõi risk, coverage, queue, reviewer quality và drift.
14. **Cập nhật có kiểm soát:** xác nhận policy mới trên holdout độc lập hoặc cohort tương lai.

### 19.1. Câu hỏi trước khi phê duyệt

- Mức selective risk nào có thể chấp nhận cho nhánh tự động?
- Coverage tối thiểu cần đạt là bao nhiêu?
- Referral rate có nằm trong năng lực review không?
- Case nào phải chuyển cấp dù confidence cao?
- Người duyệt có đủ dữ liệu và chuyên môn không?
- SLA có phù hợp với mức độ tác động của quyết định không?
- Nhóm nào có coverage thấp hoặc thời gian chờ dài hơn?
- Có audit ngẫu nhiên nhóm auto-accepted không?
- Khi queue quá tải, fallback là gì?
- Ai có quyền thay đổi threshold và chính sách referral?

### 19.2. Fallback an toàn

Khi hệ thống phát hiện OOD, lỗi dữ liệu hoặc hàng đợi vượt capacity, fallback có thể gồm:

- Ngừng tự động xử lý loại đầu vào chưa được kiểm chứng;
- Chuyển case rủi ro cao đến chuyên gia;
- Yêu cầu thêm dữ liệu;
- Giảm tốc độ nhận case hoặc mở rộng queue đã được phê duyệt;
- Giữ nguyên trạng thái chờ thay vì tự gán nhãn;
- Thông báo rõ backlog và phần chưa được xử lý.

Không tự động chấp nhận các mẫu bị từ chối chỉ để đạt coverage hoặc giảm backlog. Mọi fallback cần có log và được đánh giá như một phần của policy.

## 20. Bài tập tự luyện

### Bài 1 – Tính coverage và selective risk

Một tập đánh giá có 1.000 mẫu. Mô hình chấp nhận 750 mẫu và dự đoán sai 30 mẫu trong số đó.

1. Tính coverage.
2. Tính referral rate.
3. Tính selective risk và selective accuracy.
4. Có thể kết luận hệ thống đầu-cuối có lỗi 4% không? Vì sao?

### Bài 2 – Chọn threshold theo risk và capacity

Một validation set có 2.000 mẫu. Các threshold cho kết quả:

| Threshold | Coverage | Selective risk | Referral count |
|---:|---:|---:|---:|
| 0.60 | 95% | 8.0% | 100 |
| 0.70 | 88% | 5.0% | 240 |
| 0.80 | 75% | 2.5% | 500 |
| 0.90 | 52% | 1.0% | 960 |

Risk mục tiêu tối đa 3%, và đội review xử lý được tối đa 550 case trong kỳ.

1. Những threshold nào thỏa cả hai ràng buộc?
2. Chọn threshold nào nếu muốn coverage lớn nhất?
3. Referral rate ở threshold được chọn là bao nhiêu?
4. Vì sao vẫn cần xác nhận trên test độc lập?

### Bài 3 – Conformal prediction

Một bộ phân loại có 4 lớp. Với một mẫu mới, prediction set là {A}; với mẫu khác là {B, C}; mẫu thứ ba có tập rỗng.

1. Mẫu nào có thể được cân nhắc tự động chấp nhận theo singleton rule?
2. Hai mẫu còn lại nên được xử lý thế nào?
3. Marginal coverage \(1-\alpha\) của conformal có bảo đảm lỗi trên nhóm singleton không vượt \(\alpha\) không?
4. Nêu một giả định quan trọng để có bảo đảm conformal.

### Bài 4 – Đánh giá human review

Một hệ thống có coverage 80%. Trong 20% referral, 90% case được xử lý xong; reviewer sai 4% trên số case đã xử lý. Selective risk của mô hình tự động là 3%.

1. Tính tỷ lệ case unresolved trên toàn bộ đầu vào.
2. Nếu mọi case đã xử lý có cùng loss 0–1, công thức nào dùng để tính end-to-end risk trên các case đã giải quyết?
3. Vì sao không được bỏ qua unresolved case?
4. Nêu hai cách audit chất lượng reviewer.

### Bài 5 – Công bằng và selective labels

Một nhóm người dùng có coverage 95%, nhóm khác có coverage 60%. Nhóm có coverage thấp phải chờ review lâu hơn. Nhãn thật hiện chỉ có ở các case referral.

1. Vì sao dữ liệu hiện có không đủ để ước lượng selective risk của nhóm auto-accepted?
2. Nên bổ sung loại audit nào?
3. Ngoài coverage, cần so sánh những metric nào?
4. Vì sao referral rate cao không tự động chứng minh hệ thống công bằng?
5. Nêu một rủi ro khi chỉ dùng quyết định reviewer làm nhãn huấn luyện.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Coverage là \(750/1000=75\%\); referral rate là 25%. Selective risk là \(30/750=4\%\), selective accuracy là 96%. Chưa thể kết luận end-to-end risk vì chưa biết kết quả của 250 mẫu referral, bao nhiêu được giải quyết và lỗi của người duyệt.

**Bài 2.** Threshold 0.80 có risk 2.5% và referral 500, thỏa cả hai ràng buộc. Threshold 0.90 cũng thỏa nhưng coverage thấp hơn. Chọn 0.80 để có coverage lớn nhất. Referral rate là \(1-0.75=25\%\). Test độc lập cần thiết vì threshold được chọn trên validation và risk có thể thay đổi theo phân phối mới.

**Bài 3.** Tập {A} là singleton, có thể cân nhắc tự động chấp nhận. Tập {B,C} cần review vì còn nhiều lớp phù hợp; tập rỗng cần xử lý theo fallback hoặc chuyên gia. Marginal coverage không bảo đảm lỗi có điều kiện trên singleton dưới \(\alpha\). Bảo đảm conformal dựa trên giả định exchangeability giữa calibration data và mẫu tương lai, cùng quy trình hiệu chỉnh phù hợp.

**Bài 4.** Referral là 20%; unresolved trong referral là 10%, nên unresolved toàn bộ là \(20\%\times10\%=2\%\). Với case đã giải quyết, risk có điều kiện là \((0.8\times0.03+0.2\times0.90\times0.04)/0.98\approx3.18\%\). Unresolved phải báo riêng vì có thể chứa rủi ro chưa biết và thời gian chờ có thể gây hại. Audit có thể double review một mẫu con và adjudication bởi chuyên gia độc lập.

**Bài 5.** Chỉ có nhãn referral nên thiếu ground truth cho nhóm auto-accepted; đây là selective-label bias. Cần audit ngẫu nhiên một phần nhóm auto-accepted, có thể phân tầng để đủ support cho các nhóm. So sánh selective risk, referral rate, review time, SLA, human error, override, escalation và end-to-end outcomes. Referral rate cao có thể bảo vệ khỏi tự động hóa sai nhưng cũng gây chậm trễ hoặc chi phí không đều. Chỉ học từ reviewer decision có thể khuếch đại sai lệch hoặc bất đồng của reviewer thành nhãn huấn luyện.

</details>

## 21. Mẫu đặc tả selective prediction và human referral

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Quyết định nào được tự động hóa và hậu quả của lỗi |
| Target/loss | Nhãn, loại lỗi, trọng số và đơn vị đánh giá |
| Model | Model version, feature và preprocessing |
| Uncertainty signal | Confidence, margin, entropy, ensemble, OOD hoặc conformal |
| Selection rule | Threshold, prediction-set rule và reason code |
| Coverage | Coverage tổng và theo nhóm |
| Selective risk | Loss trên nhánh auto, support và khoảng bất định |
| Referral | Referral rate, volume, queue và routing |
| Human review | Rubric, reviewer group, escalation và adjudication |
| Capacity | Throughput, review time, buffer và SLA |
| End-to-end | Human error, unresolved, delay và total risk |
| Fairness | Coverage/risk/referral time/outcome theo nhóm |
| Audit | Tỷ lệ random audit nhóm auto-accepted và sampling design |
| Validation | Cách chọn threshold, split và calibration |
| Test | Holdout độc lập và metric đã khóa |
| Monitoring | Drift, OOD, coverage, risk, backlog và reviewer quality |
| Fallback | Hành động khi OOD hoặc queue quá tải |
| Reproducibility | Data/model/policy version, code, seed và log |

**Nguyên tắc cốt lõi:** Selective prediction cho phép mô hình tự xử lý những trường hợp đủ tin cậy và abstain trên phần còn lại. Đánh giá phải luôn ghép coverage với selective risk và referral workload; giảm lỗi tự động bằng cách chuyển gần hết mẫu cho con người không phải là một hệ thống hữu ích nếu hàng đợi không thể xử lý. Confidence, margin, entropy, OOD và conformal sets đều có giới hạn; hãy chọn rule trên validation, đo risk thực tế trên nhóm được chấp nhận và giữ test độc lập. Human review cũng có thể sai hoặc chậm, nên cần đo end-to-end outcome, fairness theo nhóm, audit ngẫu nhiên nhánh tự động và có fallback rõ ràng khi quá tải.
